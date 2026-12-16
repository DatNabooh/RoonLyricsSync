import threading

from core.config import AppConfig
from core.models import LyricsResult, ProviderError, ProviderFatalError, ResultStatus, TrackInfo
from core.processor import process_track
from core.providers import LyricsProvider

SYNCED = "[00:01.00] Hello\n[00:02.50] World"
PLAIN = "Hello\nWorld"


class FakeProvider(LyricsProvider):
    def __init__(self, name, *, synced=False, bundles=False, result=None, error=None, config=None):
        super().__init__(None, config or AppConfig())
        self.name = name
        self.supports_synced = synced
        self.bundles_plain = bundles
        self._result = result
        self._error = error
        self.calls = []

    def fetch(self, track, *, want_synced, want_plain, cancel=None):
        self.calls.append((want_synced, want_plain))
        if self._error:
            raise self._error
        return self._result


def make_track(**kwargs):
    defaults = dict(path="C:/music/Artist - Song.flac", format="FLAC", artist="Artist", title="Song", duration=200.0)
    defaults.update(kwargs)
    return TrackInfo(**defaults)


def run(track, providers, **config_overrides):
    config = AppConfig(dry_run=True)
    for key, value in config_overrides.items():
        setattr(config, key, value)
    return process_track(track, config, providers, threading.Event())


def test_existing_synced_is_skipped_without_network():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(tag_lyrics="[00:01.00] old"), [provider])
    assert outcome.status == ResultStatus.SKIPPED
    assert provider.calls == []


def test_empty_file_gets_synced_lyrics():
    provider = FakeProvider("A", synced=True, bundles=True, result=LyricsResult("A", synced=SYNCED, plain=PLAIN))
    outcome = run(make_track(), [provider])
    assert outcome.status == ResultStatus.SYNCED
    assert outcome.action.startswith("Simulé : tag LYRICS")
    assert outcome.lyrics == SYNCED


def test_synced_preferred_across_providers():
    first = FakeProvider("LRCLIB", synced=True, bundles=True, result=LyricsResult("LRCLIB", plain=PLAIN))
    second = FakeProvider("MXM", synced=True, result=LyricsResult("MXM", synced=SYNCED))
    outcome = run(make_track(), [first, second])
    assert outcome.status == ResultStatus.SYNCED
    assert outcome.provider == "MXM"


def test_plain_fallback_respects_priority_order():
    lrclib = FakeProvider("LRCLIB", synced=True, bundles=True, result=None)
    genius = FakeProvider("Genius", result=LyricsResult("Genius", plain="From genius"))
    ovh = FakeProvider("Ovh", result=LyricsResult("Ovh", plain="From ovh"))
    outcome = run(make_track(), [lrclib, genius, ovh])
    assert outcome.status == ResultStatus.PLAIN
    assert outcome.provider == "Genius"
    assert len(lrclib.calls) == 1
    assert ovh.calls == []


def test_existing_plain_replaced_only_by_synced():
    plain_only = FakeProvider("A", synced=True, bundles=True, result=LyricsResult("A", plain=PLAIN))
    genius = FakeProvider("Genius", result=LyricsResult("Genius", plain=PLAIN))
    outcome = run(make_track(tag_lyrics="Old plain"), [plain_only, genius])
    assert outcome.status == ResultStatus.NOT_FOUND
    assert genius.calls == []

    synced = FakeProvider("A", synced=True, bundles=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(tag_lyrics="Old plain"), [synced])
    assert outcome.status == ResultStatus.SYNCED
    assert "remplace" in outcome.action


def test_instrumental_flag_from_provider():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", instrumental=True))
    assert run(make_track(), [provider]).status == ResultStatus.INSTRUMENTAL


def test_instrumental_title_skips_network():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(title="Song (Instrumental)"), [provider])
    assert outcome.status == ResultStatus.INSTRUMENTAL
    assert provider.calls == []


def test_instrumental_title_processed_when_option_disabled():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(title="Song (Instrumental)"), [provider], ignore_instrumental=False)
    assert outcome.status == ResultStatus.SYNCED


def test_network_errors_only_give_error_status():
    provider = FakeProvider("A", synced=True, error=ProviderError("timeout"))
    outcome = run(make_track(), [provider])
    assert outcome.status == ResultStatus.ERROR
    assert "timeout" in outcome.reason


def test_fatal_error_disables_provider():
    provider = FakeProvider("MXM", synced=True, error=ProviderFatalError("clé API invalide (401)"))
    outcome = run(make_track(), [provider])
    assert not provider.is_active()
    assert any("désactivé" in warning for warning in outcome.warnings)


def test_external_mode_targets_sidecar():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(), [provider], output_mode="external")
    assert "Artist - Song.lrc" in outcome.action
    assert "tag" not in outcome.action

    plain = FakeProvider("A", synced=True, bundles=True, result=LyricsResult("A", plain=PLAIN))
    outcome = run(make_track(), [plain], output_mode="both", plain_extension=".txt")
    assert "tag LYRICS" in outcome.action and "Artist - Song.txt" in outcome.action


def test_both_mode_with_synced_tags_writes_only_sidecar():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(tag_lyrics="[00:01.00] old"), [provider], output_mode="both")
    assert outcome.status == ResultStatus.SYNCED
    assert "tag" not in outcome.action
    assert ".lrc" in outcome.action


def test_force_rewrites_existing_synced_with_synced():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(tag_lyrics="[00:01.00] old"), [provider], force_rewrite=True)
    assert outcome.status == ResultStatus.SYNCED
    assert "remplace les paroles synchronisées existantes" in outcome.action


def test_force_never_downgrades_synced_to_plain():
    lrclib = FakeProvider("LRCLIB", synced=True, bundles=True, result=LyricsResult("LRCLIB", plain=PLAIN))
    genius = FakeProvider("Genius", result=LyricsResult("Genius", plain=PLAIN))
    outcome = run(make_track(tag_lyrics="[00:01.00] old"), [lrclib, genius], force_rewrite=True)
    assert outcome.status == ResultStatus.NOT_FOUND
    assert "existantes conservées" in outcome.action
    assert genius.calls == []


def test_force_rewrites_existing_plain_with_plain():
    provider = FakeProvider("Genius", result=LyricsResult("Genius", plain=PLAIN))
    outcome = run(make_track(tag_lyrics="Wrong lyrics"), [provider], force_rewrite=True)
    assert outcome.status == ResultStatus.PLAIN
    assert "remplace les paroles brutes" in outcome.action


def test_force_in_both_mode_writes_plain_only_where_allowed():
    plain = FakeProvider("A", synced=True, bundles=True, result=LyricsResult("A", plain=PLAIN))
    track = make_track(tag_lyrics="[00:01.00] old", sidecar_path="C:/music/Artist - Song.txt", sidecar_lyrics="Old")
    outcome = run(track, [plain], force_rewrite=True, output_mode="both")
    assert outcome.status == ResultStatus.PLAIN
    assert "tag" not in outcome.action
    assert "Artist - Song.txt" in outcome.action


def test_missing_metadata_is_not_searched():
    provider = FakeProvider("A", synced=True, result=LyricsResult("A", synced=SYNCED))
    outcome = run(make_track(artist=""), [provider])
    assert outcome.status == ResultStatus.NOT_FOUND
    assert provider.calls == []
