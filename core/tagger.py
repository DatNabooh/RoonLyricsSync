from __future__ import annotations

import os
import tempfile

from mutagen import File as MutagenFile
from mutagen.dsf import DSF
from mutagen.flac import FLAC
from mutagen.id3 import USLT, Encoding
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.oggflac import OggFLAC
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis
from mutagen.wave import WAVE

from .i18n import tr

FORMAT_BY_EXTENSION = {
    ".flac": "FLAC",
    ".ogg": "OGG",
    ".opus": "OPUS",
    ".mp3": "MP3",
    ".m4a": "M4A",
    ".mp4": "MP4",
    ".dsf": "DSF",
    ".wav": "WAV",
}

VORBIS_FORMATS = {"FLAC", "OGG", "OPUS"}
ID3_FORMATS = {"MP3", "DSF", "WAV"}
MP4_FORMATS = {"M4A", "MP4"}

LYRICS_FIELD = {
    "FLAC": "LYRICS",
    "OGG": "LYRICS",
    "OPUS": "LYRICS",
    "MP3": "USLT",
    "DSF": "USLT",
    "WAV": "USLT",
    "M4A": "©lyr",
    "MP4": "©lyr",
}

MP4_LYRICS_KEY = "\xa9lyr"


class TagError(Exception):
    pass


def format_for(path: str) -> str | None:
    return FORMAT_BY_EXTENSION.get(os.path.splitext(path)[1].lower())


def _open(path: str, fmt: str):
    if fmt == "FLAC":
        return FLAC(path)
    if fmt in ("OGG", "OPUS"):
        audio = MutagenFile(path, options=[OggVorbis, OggOpus, OggFLAC])
        if audio is None:
            raise TagError(tr("flux Ogg non reconnu"))
        return audio
    if fmt == "MP3":
        return MP3(path)
    if fmt in MP4_FORMATS:
        return MP4(path)
    if fmt == "DSF":
        return DSF(path)
    if fmt == "WAV":
        return WAVE(path)
    raise TagError(tr("format non supporté : {fmt}", fmt=fmt))


def _vorbis_get(tags, key: str) -> str:
    if tags is None:
        return ""
    try:
        values = tags[key]
    except KeyError:
        return ""
    return str(values[0]) if values else ""


def _id3_text(tags, frame_id: str) -> str:
    if tags is None:
        return ""
    frame = tags.get(frame_id)
    if frame is None or not getattr(frame, "text", None):
        return ""
    return str(frame.text[0])


def _id3_main_lyrics_frame(tags):
    if tags is None:
        return None
    for frame in tags.getall("USLT"):
        if frame.text and frame.text.strip():
            return frame
    return None


def _mp4_text(tags, key: str) -> str:
    if tags is None:
        return ""
    values = tags.get(key)
    if not values:
        return ""
    return str(values[0])


def read_metadata(path: str, fmt: str) -> dict:
    audio = _open(path, fmt)
    tags = audio.tags
    if fmt in VORBIS_FORMATS:
        meta = {
            "artist": _vorbis_get(tags, "artist"),
            "album_artist": _vorbis_get(tags, "albumartist") or _vorbis_get(tags, "album artist"),
            "album": _vorbis_get(tags, "album"),
            "title": _vorbis_get(tags, "title"),
            "subtitle": _vorbis_get(tags, "subtitle") or _vorbis_get(tags, "version"),
            "lyrics": _vorbis_get(tags, "lyrics") or _vorbis_get(tags, "unsyncedlyrics"),
        }
    elif fmt in ID3_FORMATS:
        frame = _id3_main_lyrics_frame(tags)
        meta = {
            "artist": _id3_text(tags, "TPE1"),
            "album_artist": _id3_text(tags, "TPE2"),
            "album": _id3_text(tags, "TALB"),
            "title": _id3_text(tags, "TIT2"),
            "subtitle": _id3_text(tags, "TIT3"),
            "lyrics": frame.text if frame is not None else "",
        }
    else:
        meta = {
            "artist": _mp4_text(tags, "\xa9ART"),
            "album_artist": _mp4_text(tags, "aART"),
            "album": _mp4_text(tags, "\xa9alb"),
            "title": _mp4_text(tags, "\xa9nam"),
            "subtitle": "",
            "lyrics": _mp4_text(tags, MP4_LYRICS_KEY),
        }
    meta["duration"] = float(getattr(audio.info, "length", 0.0) or 0.0)
    return meta


def _write_id3(audio, text: str) -> None:
    if audio.tags is None:
        audio.add_tags()
    tags = audio.tags
    # On conserve la version ID3 existante pour ne pas convertir les autres frames.
    v2_version = 4 if tags.version and tags.version[1] >= 4 else 3
    encoding = Encoding.UTF8 if v2_version == 4 else Encoding.UTF16

    frames = tags.getall("USLT")
    main = _id3_main_lyrics_frame(tags)
    lang = main.lang if main is not None and main.lang else "eng"
    # Seules les paroles principales sont remplacées ; les USLT décrits (traductions...) restent.
    kept = [frame for frame in frames if frame.desc and frame is not main]
    tags.delall("USLT")
    for frame in kept:
        tags.add(frame)
    tags.add(USLT(encoding=encoding, lang=lang, desc="", text=text))
    audio.save(v2_version=v2_version)


def write_tag_lyrics(path: str, fmt: str, text: str) -> None:
    if not os.access(path, os.W_OK):
        raise TagError(tr("fichier en lecture seule"))
    try:
        audio = _open(path, fmt)
        if fmt in VORBIS_FORMATS:
            if audio.tags is None:
                audio.add_tags()
            audio.tags["LYRICS"] = [text]
            audio.save()
        elif fmt in MP4_FORMATS:
            if audio.tags is None:
                audio.add_tags()
            audio.tags[MP4_LYRICS_KEY] = [text]
            audio.save()
        else:
            _write_id3(audio, text)
    except TagError:
        raise
    except Exception as exc:  # mutagen lève des exceptions variées sur des fichiers atypiques
        raise TagError(tr("écriture impossible ({error})", error=f"{type(exc).__name__}: {exc}")) from exc


def read_sidecar(path: str) -> tuple[str, str]:
    base = os.path.splitext(path)[0]
    for candidate in (base + ".lrc", base + ".txt"):
        if os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8-sig", errors="replace") as handle:
                    return candidate, handle.read()
            except OSError:
                return candidate, ""
    return "", ""


def sidecar_target(path: str, synced: bool, plain_extension: str) -> str:
    return os.path.splitext(path)[0] + (".lrc" if synced else plain_extension)


def write_sidecar(target: str, text: str) -> None:
    directory = os.path.dirname(target) or "."
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".rls-", suffix=".tmp", dir=directory)
    except OSError as exc:
        raise TagError(tr("dossier non accessible en écriture ({error})", error=exc)) from exc
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text + "\n")
        os.replace(tmp_path, target)
    except OSError as exc:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise TagError(tr("écriture du fichier externe impossible ({error})", error=exc)) from exc
