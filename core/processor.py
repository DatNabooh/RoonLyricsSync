from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field

from . import tagger
from .config import AppConfig
from .formatter import (
    classify,
    clean_for_roon,
    clean_plain,
    count_lines,
    is_instrumental_text,
    looks_instrumental,
)
from .i18n import tr
from .models import (
    KIND_LABELS,
    LyricsKind,
    LyricsResult,
    OperationCancelled,
    OutputMode,
    ProviderError,
    ProviderFatalError,
    ResultStatus,
    TrackInfo,
    TrackOutcome,
)
from .providers import LyricsProvider

TARGET_TAGS = "tags"
TARGET_FILE = "file"


def targets_for(output_mode: str) -> list[str]:
    if output_mode == OutputMode.EXTERNAL.value:
        return [TARGET_FILE]
    if output_mode == OutputMode.BOTH.value:
        return [TARGET_TAGS, TARGET_FILE]
    return [TARGET_TAGS]


def kind_label(kind: LyricsKind) -> str:
    return tr(KIND_LABELS[kind])


def describe_state(track: TrackInfo) -> str:
    parts = [tr("Tags : {kind}", kind=kind_label(classify(track.tag_lyrics)))]
    if track.sidecar_path:
        extension = os.path.splitext(track.sidecar_path)[1]
        parts.append(tr("{ext} : {kind}", ext=extension, kind=kind_label(classify(track.sidecar_lyrics))))
    return " · ".join(parts)


@dataclass
class FoundLyrics:
    kind: LyricsKind
    text: str
    provider: str


@dataclass
class SearchResult:
    found: FoundLyrics | None = None
    instrumental_by: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    answered: int = 0


def _check_cancel(cancel: threading.Event) -> None:
    if cancel.is_set():
        raise OperationCancelled()


def _call(
    provider: LyricsProvider,
    track: TrackInfo,
    want_synced: bool,
    want_plain: bool,
    cancel: threading.Event,
    result: SearchResult,
) -> LyricsResult | None:
    _check_cancel(cancel)
    try:
        response = provider.fetch(track, want_synced=want_synced, want_plain=want_plain, cancel=cancel)
    except OperationCancelled:
        raise
    except ProviderFatalError as exc:
        provider.disable(str(exc))
        result.warnings.append(
            tr("{provider} désactivé pour cette session : {error}", provider=provider.name, error=exc)
        )
        return None
    except ProviderError as exc:
        result.errors.append(tr("{provider} : {error}", provider=provider.name, error=exc))
        return None
    except Exception as exc:  # un fournisseur défaillant ne doit pas interrompre le traitement
        result.errors.append(
            tr(
                "{provider} : erreur inattendue ({error})",
                provider=provider.name,
                error=f"{type(exc).__name__}: {exc}",
            )
        )
        return None
    result.answered += 1
    return response


def search_lyrics(
    track: TrackInfo,
    providers: list[LyricsProvider],
    want_plain: bool,
    ignore_instrumental: bool,
    cancel: threading.Event,
) -> SearchResult:
    result = SearchResult()
    cache: dict[str, LyricsResult | None] = {}

    # Passe 1 : paroles synchronisées sur toutes les sources capables d'en fournir.
    for provider in providers:
        if not (provider.supports_synced and provider.is_active()):
            continue
        response = _call(provider, track, True, False, cancel, result)
        cache[provider.name] = response
        if response is None:
            continue
        if response.instrumental:
            result.instrumental_by = result.instrumental_by or provider.name
            if ignore_instrumental:
                return result
        if response.synced:
            text = clean_for_roon(response.synced)
            if text:
                result.found = FoundLyrics(LyricsKind.SYNCED, text, provider.name)
                return result

    if not want_plain:
        return result

    # Passe 2 : repli sur les paroles brutes, dans l'ordre de priorité.
    for provider in providers:
        if not (provider.supports_plain and provider.is_active()):
            continue
        if provider.bundles_plain and provider.name in cache:
            response = cache[provider.name]
        else:
            response = _call(provider, track, False, True, cancel, result)
        if response is None:
            continue
        if response.instrumental:
            result.instrumental_by = result.instrumental_by or provider.name
            if ignore_instrumental:
                return result
        if response.plain:
            text = clean_plain(response.plain)
            if is_instrumental_text(text):
                result.instrumental_by = result.instrumental_by or provider.name
                if ignore_instrumental:
                    return result
                continue
            if text:
                result.found = FoundLyrics(LyricsKind.PLAIN, text, provider.name)
                return result
    return result


def process_track(
    track: TrackInfo,
    config: AppConfig,
    providers: list[LyricsProvider],
    cancel: threading.Event,
) -> TrackOutcome:
    try:
        return _process(track, config, providers, cancel)
    except OperationCancelled:
        return TrackOutcome(ResultStatus.CANCELLED, "—", tr("Annulé"))


def _process(
    track: TrackInfo,
    config: AppConfig,
    providers: list[LyricsProvider],
    cancel: threading.Event,
) -> TrackOutcome:
    if track.error:
        return TrackOutcome(ResultStatus.ERROR, tr("Erreur"), track.error, reason=track.error)

    if config.ignore_instrumental and looks_instrumental(track.title, track.subtitle):
        return TrackOutcome(
            ResultStatus.INSTRUMENTAL,
            tr("Instrumental"),
            tr("Ignoré : piste instrumentale (d'après le titre)"),
        )

    states = {
        target: classify(track.tag_lyrics if target == TARGET_TAGS else track.sidecar_lyrics)
        for target in targets_for(config.output_mode)
    }
    if config.force_rewrite:
        pending = dict(states)
    else:
        pending = {target: state for target, state in states.items() if state != LyricsKind.SYNCED}
    if not pending:
        return TrackOutcome(ResultStatus.SKIPPED, "—", tr("Ignoré : paroles synchronisées déjà présentes"))

    if not track.title or not track.search_artist:
        return TrackOutcome(
            ResultStatus.NOT_FOUND,
            tr("Introuvable"),
            tr("Aucune recherche : artiste ou titre manquant"),
            reason=tr("Métadonnées insuffisantes (artiste ou titre manquant)"),
        )

    if not any(provider.is_active() for provider in providers):
        message = tr("Aucune source de paroles active")
        return TrackOutcome(ResultStatus.ERROR, tr("Erreur"), message, reason=message)

    # Forcé ou non, des paroles synchronisées ne sont jamais remplacées par des brutes.
    plain_targets = {
        target
        for target, state in pending.items()
        if state == LyricsKind.NONE or (config.force_rewrite and state == LyricsKind.PLAIN)
    }
    want_plain = bool(plain_targets)
    search = search_lyrics(track, providers, want_plain, config.ignore_instrumental, cancel)
    warnings = search.warnings + search.errors

    found = search.found
    if found is None:
        if search.instrumental_by:
            return TrackOutcome(
                ResultStatus.INSTRUMENTAL,
                tr("Instrumental"),
                tr("Ignoré : piste instrumentale ({provider})", provider=search.instrumental_by),
                provider=search.instrumental_by,
                warnings=search.warnings,
            )
        if search.errors and search.answered == 0:
            message = " ; ".join(search.errors)
            return TrackOutcome(
                ResultStatus.ERROR,
                tr("Erreur"),
                tr("Recherche impossible : {details}", details=message),
                reason=message,
                warnings=search.warnings,
            )
        if not want_plain:
            return TrackOutcome(
                ResultStatus.NOT_FOUND,
                tr("Introuvable"),
                tr("Aucune version synchronisée — paroles existantes conservées"),
                reason=tr("Aucune version synchronisée trouvée (paroles existantes conservées)"),
                warnings=warnings,
            )
        return TrackOutcome(
            ResultStatus.NOT_FOUND,
            tr("Introuvable"),
            tr("Aucune modification"),
            reason=tr("Aucune parole trouvée sur les sources actives"),
            warnings=warnings,
        )

    found_label = kind_label(found.kind)
    to_write = [
        target for target in pending if found.kind == LyricsKind.SYNCED or target in plain_targets
    ]
    if not to_write:
        return TrackOutcome(
            ResultStatus.SKIPPED,
            found_label,
            tr("Ignoré : paroles brutes déjà présentes (aucune version synchronisée)"),
            provider=found.provider,
            lyrics=found.text,
            warnings=warnings,
        )

    _check_cancel(cancel)

    written: list[str] = []
    failures: list[str] = []
    for target in to_write:
        if target == TARGET_TAGS:
            label = tr("tag {field}", field=tagger.LYRICS_FIELD.get(track.format, "LYRICS"))
            if not config.dry_run:
                try:
                    tagger.write_tag_lyrics(track.path, track.format, found.text)
                except tagger.TagError as exc:
                    failures.append(tr("{target} : {error}", target=label, error=exc))
                    continue
        else:
            destination = tagger.sidecar_target(
                track.path, found.kind == LyricsKind.SYNCED, config.plain_extension
            )
            label = os.path.basename(destination)
            if not config.dry_run:
                try:
                    tagger.write_sidecar(destination, found.text)
                except tagger.TagError as exc:
                    failures.append(tr("{target} : {error}", target=label, error=exc))
                    continue
        written.append(label)

    action = ""
    if written:
        action = tr(
            "{prefix} : {targets} ← {details}",
            prefix=tr("Simulé") if config.dry_run else tr("Écrit"),
            targets=" + ".join(written),
            details=tr(
                "{kind}, {count} lignes, {provider}",
                kind=found_label,
                count=count_lines(found.text),
                provider=found.provider,
            ),
        )
        replaced = {pending[target] for target in to_write}
        if LyricsKind.SYNCED in replaced:
            action += tr(" — remplace les paroles synchronisées existantes")
        elif LyricsKind.PLAIN in replaced:
            action += tr(" — remplace les paroles brutes")

    status = ResultStatus.SYNCED if found.kind == LyricsKind.SYNCED else ResultStatus.PLAIN
    reason = ""
    if failures:
        status = ResultStatus.ERROR
        reason = " ; ".join(failures)
        if action:
            action = tr("{action} | Échec : {reason}", action=action, reason=reason)
        else:
            action = tr("Échec : {reason}", reason=reason)

    return TrackOutcome(
        status,
        found_label,
        action,
        reason=reason,
        provider=found.provider,
        lyrics=found.text,
        warnings=warnings,
    )
