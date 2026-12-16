from __future__ import annotations

import re
import threading
import time
from html.parser import HTMLParser
from urllib.parse import quote

import httpx

from . import APP_NAME, APP_VERSION
from .config import AppConfig
from .formatter import clean_title, primary_artist, similarity
from .i18n import tr
from .models import LyricsResult, OperationCancelled, ProviderError, ProviderFatalError, TrackInfo

USER_AGENT = f"{APP_NAME}/{APP_VERSION} (desktop lyrics tagger for Roon)"


def _check_cancel(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise OperationCancelled()


def _sleep(delay: float, cancel: threading.Event | None) -> None:
    if delay <= 0:
        return
    if cancel is None:
        time.sleep(delay)
    elif cancel.wait(delay):
        raise OperationCancelled()


class RateLimiter:
    """Impose un intervalle minimal entre deux requêtes, tous threads confondus."""

    def __init__(self, interval: float):
        self.interval = max(0.0, interval)
        self._lock = threading.Lock()
        self._next_slot = 0.0

    def wait(self, cancel: threading.Event | None = None) -> None:
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.interval
        _sleep(slot - now, cancel)


class HttpClient:
    def __init__(self, timeout: float, retries: int):
        self.retries = max(0, retries)
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=min(timeout, 10.0)),
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
        )

    def close(self) -> None:
        self._client.close()

    @staticmethod
    def _retry_after(response: httpx.Response) -> float:
        value = response.headers.get("Retry-After", "")
        try:
            return min(max(float(value), 0.0), 60.0)
        except ValueError:
            return 0.0

    def get(
        self,
        url: str,
        *,
        params: dict | None = None,
        headers: dict | None = None,
        limiter: RateLimiter | None = None,
        cancel: threading.Event | None = None,
    ) -> httpx.Response:
        if params:
            params = {key: value for key, value in params.items() if value not in (None, "")}
        last_error = ""
        for attempt in range(self.retries + 1):
            _check_cancel(cancel)
            if limiter is not None:
                limiter.wait(cancel)
            try:
                response = self._client.get(url, params=params, headers=headers)
            except httpx.TransportError as exc:
                last_error = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
                delay = min(30.0, 2.0 ** attempt)
            else:
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}"
                    delay = self._retry_after(response) or min(30.0, 2.0 ** attempt)
                else:
                    return response
            if attempt < self.retries:
                _sleep(delay, cancel)
        raise ProviderError(
            tr("échec réseau après {count} tentative(s) ({error})", count=self.retries + 1, error=last_error)
        )


class LyricsProvider:
    name = "base"
    supports_synced = False
    supports_plain = True
    # True si un appel renvoie déjà synchronisé ET brut (pas besoin d'un second appel).
    bundles_plain = False

    def __init__(self, http: HttpClient | None, config: AppConfig):
        self.http = http
        self.config = config
        self.limiter = RateLimiter(config.request_delay)
        self.disabled_reason = ""

    def is_configured(self) -> bool:
        return True

    def is_active(self) -> bool:
        return not self.disabled_reason and self.is_configured()

    def disable(self, reason: str) -> None:
        self.disabled_reason = reason

    def fetch(
        self,
        track: TrackInfo,
        *,
        want_synced: bool,
        want_plain: bool,
        cancel: threading.Event | None = None,
    ) -> LyricsResult | None:
        raise NotImplementedError

    def _get(self, url: str, cancel: threading.Event | None, **kwargs) -> httpx.Response:
        if self.http is None:
            raise ProviderError(tr("client HTTP non initialisé"))
        return self.http.get(url, limiter=self.limiter, cancel=cancel, **kwargs)

    @staticmethod
    def _json(response: httpx.Response):
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(tr("réponse JSON invalide")) from exc


class LrclibProvider(LyricsProvider):
    name = "LRCLIB"
    supports_synced = True
    bundles_plain = True
    BASE_URL = "https://lrclib.net/api"
    DURATION_TOLERANCE = 3.0

    def is_configured(self) -> bool:
        return self.config.lrclib_enabled

    def fetch(self, track, *, want_synced, want_plain, cancel=None):
        artist, title = track.search_artist, track.title
        record = None
        if track.album and track.duration > 0:
            record = self._get_exact(artist, title, track.album, track.duration, cancel)
        if record is None:
            record = self._search(artist, title, track.duration, cancel)
        if record is None:
            alt_artist, alt_title = primary_artist(artist), clean_title(title)
            if (alt_artist, alt_title) != (artist, title):
                record = self._search(alt_artist, alt_title, track.duration, cancel)
        if record is None:
            return None
        return LyricsResult(
            provider=self.name,
            synced=record.get("syncedLyrics") or "",
            plain=record.get("plainLyrics") or "",
            instrumental=bool(record.get("instrumental")),
        )

    def _get_exact(self, artist, title, album, duration, cancel):
        response = self._get(
            f"{self.BASE_URL}/get",
            cancel,
            params={
                "artist_name": artist,
                "track_name": title,
                "album_name": album,
                "duration": int(round(duration)),
            },
        )
        if response.status_code != 200:
            return None
        try:
            data = response.json()
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def _plausible(self, artist: str, title: str, item: dict, strict: bool) -> bool:
        item_title = item.get("trackName") or ""
        item_artist = item.get("artistName") or ""
        title_score = max(similarity(title, item_title), similarity(clean_title(title), item_title))
        artist_score = max(similarity(artist, item_artist), similarity(primary_artist(artist), item_artist))
        if strict:
            return title_score >= 0.8 and artist_score >= 0.7
        return title_score >= 0.6 and artist_score >= 0.5

    def _search(self, artist, title, duration, cancel):
        response = self._get(
            f"{self.BASE_URL}/search",
            cancel,
            params={"track_name": title, "artist_name": artist},
        )
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ProviderError(tr("HTTP {code} sur /api/search", code=response.status_code))
        results = self._json(response)
        if not isinstance(results, list):
            return None

        candidates = []
        for item in results:
            if not isinstance(item, dict):
                continue
            if duration > 0:
                item_duration = item.get("duration")
                if not isinstance(item_duration, (int, float)):
                    continue
                if abs(item_duration - duration) > self.DURATION_TOLERANCE:
                    continue
                if not self._plausible(artist, title, item, strict=False):
                    continue
            elif not self._plausible(artist, title, item, strict=True):
                continue
            candidates.append(item)

        def rank(item):
            if item.get("syncedLyrics"):
                quality = 0
            elif item.get("plainLyrics"):
                quality = 1
            elif item.get("instrumental"):
                quality = 2
            else:
                quality = 3
            gap = abs((item.get("duration") or 0) - duration) if duration > 0 else 0
            return quality, gap

        if not candidates:
            return None
        best = min(candidates, key=rank)
        return None if rank(best)[0] == 3 else best


class MusixmatchProvider(LyricsProvider):
    name = "Musixmatch"
    supports_synced = True
    BASE_URL = "https://api.musixmatch.com/ws/1.1/"
    _FOOTER_RE = re.compile(r"\n*\*{3,}.*$", re.DOTALL)

    def is_configured(self) -> bool:
        return self.config.musixmatch_enabled and bool(self.config.musixmatch_api_key)

    def fetch(self, track, *, want_synced, want_plain, cancel=None):
        base_params = {
            "q_track": track.title,
            "q_artist": track.search_artist,
            "apikey": self.config.musixmatch_api_key,
        }
        result = LyricsResult(provider=self.name)
        if want_synced:
            params = dict(base_params, subtitle_format="lrc")
            if track.duration > 0:
                params["f_subtitle_length"] = int(round(track.duration))
                params["f_subtitle_length_max_deviation"] = 3
            body = self._call("matcher.subtitle.get", params, cancel)
            if body:
                subtitle = body.get("subtitle") or {}
                result.synced = subtitle.get("subtitle_body") or ""
        if want_plain:
            body = self._call("matcher.lyrics.get", base_params, cancel)
            if body:
                lyrics = body.get("lyrics") or {}
                result.instrumental = bool(lyrics.get("instrumental"))
                result.plain = self._FOOTER_RE.sub("", lyrics.get("lyrics_body") or "").strip()
        if not (result.synced or result.plain or result.instrumental):
            return None
        return result

    def _call(self, method: str, params: dict, cancel) -> dict | None:
        response = self._get(self.BASE_URL + method, cancel, params=params)
        if response.status_code != 200:
            raise ProviderError(f"HTTP {response.status_code}")
        data = self._json(response)
        try:
            message = data["message"]
            status = int(message["header"]["status_code"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderError(tr("réponse inattendue")) from exc
        if status == 200:
            body = message.get("body")
            return body if isinstance(body, dict) else None
        if status in (403, 404):
            # 403 : ressource non couverte par la clé (ex. sous-titres sur forfait gratuit)
            return None
        if status == 401:
            raise ProviderFatalError(tr("clé API invalide (401)"))
        if status == 402:
            raise ProviderFatalError(tr("quota de la clé API atteint (402)"))
        raise ProviderError(tr("statut API {status}", status=status))


class _GeniusLyricsParser(HTMLParser):
    VOID_TAGS = {"br", "img", "hr", "input", "meta", "link", "wbr", "source", "area", "col", "embed"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.skip_depth = 0
        self.current: list[str] = []
        self.containers: list[str] = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if self.depth == 0:
            if tag == "div" and attributes.get("data-lyrics-container") == "true":
                self.depth = 1
                self.current = []
            return
        if tag in self.VOID_TAGS:
            if tag == "br" and self.skip_depth == 0:
                self.current.append("\n")
            return
        self.depth += 1
        if self.skip_depth == 0 and attributes.get("data-exclude-from-selection") == "true":
            self.skip_depth = self.depth

    def handle_endtag(self, tag):
        if self.depth == 0 or tag in self.VOID_TAGS:
            return
        if self.skip_depth == self.depth:
            self.skip_depth = 0
        self.depth -= 1
        if self.depth == 0:
            self.containers.append("".join(self.current))
            self.current = []

    def handle_data(self, data):
        if self.depth > 0 and self.skip_depth == 0:
            self.current.append(data)


def extract_genius_lyrics(html: str) -> str:
    parser = _GeniusLyricsParser()
    parser.feed(html)
    parser.close()
    return "\n".join(part.strip() for part in parser.containers if part.strip())


class GeniusProvider(LyricsProvider):
    name = "Genius"
    SEARCH_URL = "https://api.genius.com/search"

    def is_configured(self) -> bool:
        return self.config.genius_enabled and bool(self.config.genius_token)

    def fetch(self, track, *, want_synced, want_plain, cancel=None):
        if not want_plain:
            return None
        artist = primary_artist(track.search_artist)
        title = clean_title(track.title)
        response = self._get(
            self.SEARCH_URL,
            cancel,
            params={"q": f"{artist} {title}"},
            headers={"Authorization": f"Bearer {self.config.genius_token}"},
        )
        if response.status_code == 401:
            raise ProviderFatalError(tr("jeton d'accès invalide (401)"))
        if response.status_code != 200:
            raise ProviderError(tr("HTTP {code} sur la recherche", code=response.status_code))
        data = self._json(response)
        hits = ((data or {}).get("response") or {}).get("hits") or []

        best, best_score = None, 0.0
        for hit in hits:
            if not isinstance(hit, dict) or hit.get("type") != "song":
                continue
            song = hit.get("result") or {}
            title_score = similarity(title, song.get("title") or "")
            artist_score = similarity(artist, (song.get("primary_artist") or {}).get("name") or "")
            if title_score < 0.75 or artist_score < 0.6:
                continue
            if title_score + artist_score > best_score:
                best, best_score = song, title_score + artist_score
        if best is None:
            return None
        if best.get("instrumental"):
            return LyricsResult(provider=self.name, instrumental=True)

        url = best.get("url")
        if not url:
            return None
        page = self._get(url, cancel, headers={"Accept": "text/html"})
        if page.status_code == 404:
            return None
        if page.status_code != 200:
            raise ProviderError(tr("HTTP {code} sur la page des paroles", code=page.status_code))
        text = extract_genius_lyrics(page.text)
        return LyricsResult(provider=self.name, plain=text) if text else None


class LyricsOvhProvider(LyricsProvider):
    name = "Lyrics.ovh"
    API_URL = "https://api.lyrics.ovh/v1/{artist}/{title}"
    _HEADER_RE = re.compile(r"^\s*Paroles de la chanson .+ par .+\n", re.IGNORECASE)

    def is_configured(self) -> bool:
        return self.config.lyricsovh_enabled

    def fetch(self, track, *, want_synced, want_plain, cancel=None):
        if not want_plain:
            return None
        url = self.API_URL.format(
            artist=quote(primary_artist(track.search_artist), safe=""),
            title=quote(clean_title(track.title), safe=""),
        )
        response = self._get(url, cancel)
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ProviderError(f"HTTP {response.status_code}")
        data = self._json(response)
        lyrics = (data or {}).get("lyrics") if isinstance(data, dict) else ""
        if not lyrics:
            return None
        lyrics = self._HEADER_RE.sub("", lyrics.replace("\r\n", "\n"), count=1)
        return LyricsResult(provider=self.name, plain=lyrics)


def build_providers(config: AppConfig, http: HttpClient | None) -> list[LyricsProvider]:
    """Ordre de priorité : LRCLIB, puis Genius, Musixmatch, Lyrics.ovh."""
    return [
        LrclibProvider(http, config),
        GeniusProvider(http, config),
        MusixmatchProvider(http, config),
        LyricsOvhProvider(http, config),
    ]
