from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from .models import LyricsKind

SYNC_DETECT_RE = re.compile(r"\[\d{2}:\d{2}\.\d{2,3}\]")

_TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_LEADING_TIMESTAMPS_RE = re.compile(r"^\s*((?:\[\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?\]\s*)+)(.*)$")
_WORD_TIMESTAMP_RE = re.compile(r"<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>")
_META_LINE_RE = re.compile(
    r"^\s*\[(ar|ti|al|au|by|length|re|ve|offset|id|la|tool|lr|#)\s*:[^\]]*\]\s*$",
    re.IGNORECASE,
)
_OFFSET_RE = re.compile(r"^\s*\[offset\s*:\s*([+-]?\d+)\s*\]\s*$", re.IGNORECASE | re.MULTILINE)
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")

_INSTRUMENTAL_RE = re.compile(
    r"\binstrumental\b|[\(\[]\s*inst(?:ru)?\.?\s*[\)\]]|\binstru\b",
    re.IGNORECASE,
)
_INSTRUMENTAL_TEXT_RE = re.compile(r"^\W*(instrumental|instru)\W*$", re.IGNORECASE)

_VERSION_SUFFIX_RE = re.compile(
    r"\s+-\s+.*\b(remaster(?:ed)?|live|version|edit|mix|mono|stereo|deluxe|bonus|demo|acoustic|single|radio)\b.*$",
    re.IGNORECASE,
)
_BRACKETS_RE = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_FEAT_SUFFIX_RE = re.compile(r"\s+(?:feat|ft|featuring)\.?\s.*$", re.IGNORECASE)
_ARTIST_SPLIT_RE = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+|\s*[;/]\s*", re.IGNORECASE)


def _normalize_newlines(text: str) -> str:
    return text.replace("﻿", "").replace("\r\n", "\n").replace("\r", "\n")


def is_synced(text: str) -> bool:
    return bool(text) and SYNC_DETECT_RE.search(text) is not None


def classify(text: str) -> LyricsKind:
    if not text or not text.strip():
        return LyricsKind.NONE
    return LyricsKind.SYNCED if is_synced(text) else LyricsKind.PLAIN


def _to_centiseconds(minutes: str, seconds: str, fraction: str | None) -> int:
    total = (int(minutes) * 60 + int(seconds)) * 100
    if fraction:
        # "4" -> 40, "45" -> 45, "456" -> 45 (troncature à 2 décimales)
        total += int(fraction.ljust(2, "0")[:2])
    return total


def format_timestamp(centiseconds: int) -> str:
    centiseconds = max(0, centiseconds)
    minutes, rest = divmod(centiseconds, 6000)
    seconds, hundredths = divmod(rest, 100)
    return f"[{minutes:02d}:{seconds:02d}.{hundredths:02d}]"


def clean_for_roon(text: str) -> str:
    """LRC ligne par ligne strict : [mm:ss.xx] texte, sans en-têtes ni balises mot-à-mot."""
    if not text:
        return ""
    text = _normalize_newlines(text)

    offset_cs = 0
    offset_match = _OFFSET_RE.search(text)
    if offset_match:
        # Un offset positif fait apparaître les paroles plus tôt.
        offset_cs = int(int(offset_match.group(1)) / 10)

    entries: list[tuple[int, int, str]] = []
    for order, raw_line in enumerate(text.split("\n")):
        if _META_LINE_RE.match(raw_line):
            continue
        match = _LEADING_TIMESTAMPS_RE.match(raw_line)
        if not match:
            continue
        stamps, body = match.groups()
        body = _WORD_TIMESTAMP_RE.sub("", body)
        body = _MULTI_SPACE_RE.sub(" ", body).strip()
        for stamp in _TIMESTAMP_RE.finditer(stamps):
            centiseconds = _to_centiseconds(*stamp.groups()) - offset_cs
            entries.append((max(0, centiseconds), order, body))

    entries.sort(key=lambda entry: (entry[0], entry[1]))
    return "\n".join(f"{format_timestamp(cs)} {body}".rstrip() for cs, _, body in entries)


def clean_plain(text: str) -> str:
    if not text:
        return ""
    text = _normalize_newlines(text)
    lines = []
    for raw_line in text.split("\n"):
        if _META_LINE_RE.match(raw_line):
            continue
        line = _WORD_TIMESTAMP_RE.sub("", raw_line)
        line = _TIMESTAMP_RE.sub("", line)
        lines.append(_MULTI_SPACE_RE.sub(" ", line).strip())
    return _MULTI_BLANK_RE.sub("\n\n", "\n".join(lines)).strip()


def count_lines(text: str) -> int:
    return sum(1 for line in text.split("\n") if line.strip())


def looks_instrumental(*fields: str) -> bool:
    return any(field and _INSTRUMENTAL_RE.search(field) for field in fields)


def is_instrumental_text(text: str) -> bool:
    return bool(text) and len(text) < 40 and _INSTRUMENTAL_TEXT_RE.match(text.strip()) is not None


def normalize_for_match(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    text = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", text)
    text = re.sub(r"\b(feat|ft|featuring)\b.*$", " ", text)
    text = text.replace("&", " and ")
    text = re.sub(r"[^\w]+", " ", text)
    return " ".join(text.split())


def similarity(a: str, b: str) -> float:
    na, nb = normalize_for_match(a), normalize_for_match(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if min(len(na), len(nb)) >= 4 and (na in nb or nb in na):
        return 0.9
    return SequenceMatcher(None, na, nb).ratio()


def clean_title(title: str) -> str:
    cleaned = _BRACKETS_RE.sub("", title or "")
    cleaned = _VERSION_SUFFIX_RE.sub("", cleaned)
    cleaned = _FEAT_SUFFIX_RE.sub("", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned or (title or "").strip()


def primary_artist(artist: str) -> str:
    parts = _ARTIST_SPLIT_RE.split(artist or "")
    first = parts[0].strip() if parts else ""
    return first or (artist or "").strip()
