from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum


class OperationCancelled(Exception):
    pass


class ProviderError(Exception):
    pass


class ProviderFatalError(ProviderError):
    """Erreur qui rend le fournisseur inutilisable pour le reste de la session (clé invalide, quota...)."""


class LyricsKind(str, Enum):
    NONE = "none"
    PLAIN = "plain"
    SYNCED = "synced"


KIND_LABELS = {
    LyricsKind.NONE: "Aucune",
    LyricsKind.PLAIN: "Brut",
    LyricsKind.SYNCED: "Sync",
}


class OutputMode(str, Enum):
    TAGS = "tags"
    EXTERNAL = "external"
    BOTH = "both"


class ResultStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SYNCED = "synced"
    PLAIN = "plain"
    INSTRUMENTAL = "instrumental"
    SKIPPED = "skipped"
    NOT_FOUND = "not_found"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class TrackInfo:
    path: str
    format: str
    artist: str = ""
    album_artist: str = ""
    album: str = ""
    title: str = ""
    subtitle: str = ""
    duration: float = 0.0
    tag_lyrics: str = ""
    sidecar_path: str = ""
    sidecar_lyrics: str = ""
    error: str = ""

    @property
    def search_artist(self) -> str:
        return self.artist or self.album_artist

    @property
    def filename(self) -> str:
        return os.path.basename(self.path)


@dataclass
class LyricsResult:
    provider: str
    synced: str = ""
    plain: str = ""
    instrumental: bool = False


@dataclass
class TrackOutcome:
    status: ResultStatus
    found: str
    action: str
    reason: str = ""
    provider: str = ""
    lyrics: str = ""
    warnings: list[str] = field(default_factory=list)
