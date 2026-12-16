from __future__ import annotations

import os
import re
import threading
from collections.abc import Iterable, Iterator

from .i18n import tr
from .models import TrackInfo
from .tagger import format_for, read_metadata, read_sidecar

_TRACK_NUMBER_RE = re.compile(r"^\s*(?:\d{1,2}[-.])?\d{1,3}\s*[-._)]?\s+")


def iter_audio_files(roots: Iterable[str], cancel: threading.Event | None = None) -> Iterator[str]:
    seen_dirs: set[str] = set()
    seen_files: set[str] = set()

    for root in roots:
        root = os.path.abspath(root)
        if os.path.isfile(root):
            key = os.path.normcase(root)
            if format_for(root) and key not in seen_files:
                seen_files.add(key)
                yield root
            continue

        stack = [root]
        while stack:
            if cancel is not None and cancel.is_set():
                return
            current = stack.pop()
            dir_key = os.path.normcase(os.path.realpath(current))
            if dir_key in seen_dirs:
                continue
            seen_dirs.add(dir_key)

            try:
                with os.scandir(current) as iterator:
                    entries = sorted(iterator, key=lambda entry: entry.name.lower())
            except OSError:
                continue

            subdirs = []
            for entry in entries:
                if entry.name.startswith((".", "$")):
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        subdirs.append(entry.path)
                        continue
                    if not entry.is_file():
                        continue
                except OSError:
                    continue
                if not format_for(entry.name):
                    continue
                file_key = os.path.normcase(os.path.abspath(entry.path))
                if file_key not in seen_files:
                    seen_files.add(file_key)
                    yield entry.path
            stack.extend(reversed(subdirs))


def _guess_from_filename(path: str) -> tuple[str, str]:
    stem = os.path.splitext(os.path.basename(path))[0]
    stripped = _TRACK_NUMBER_RE.sub("", stem).strip() or stem
    parts = [part.strip() for part in stripped.split(" - ") if part.strip()]
    if len(parts) >= 2:
        return parts[0], " - ".join(parts[1:])
    return "", stripped


def read_track(path: str) -> TrackInfo:
    fmt = format_for(path) or "?"
    track = TrackInfo(path=path, format=fmt)
    try:
        meta = read_metadata(path, fmt)
        track.artist = meta["artist"].strip()
        track.album_artist = meta["album_artist"].strip()
        track.album = meta["album"].strip()
        track.title = meta["title"].strip()
        track.subtitle = meta["subtitle"].strip()
        track.tag_lyrics = meta["lyrics"]
        track.duration = meta["duration"]
    except Exception as exc:  # fichier corrompu ou format inattendu : on le signale sans interrompre le scan
        track.error = tr("Lecture des tags impossible ({error})", error=f"{type(exc).__name__}: {exc}")

    track.sidecar_path, track.sidecar_lyrics = read_sidecar(path)

    if not track.title or not track.search_artist:
        guessed_artist, guessed_title = _guess_from_filename(path)
        if not track.title:
            track.title = guessed_title
        if not track.search_artist and guessed_artist:
            track.artist = guessed_artist
    return track
