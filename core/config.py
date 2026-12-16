from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import APP_NAME
from .models import OutputMode


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return Path(base) / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.json"


@dataclass
class AppConfig:
    folders: list[str] = field(default_factory=list)
    output_mode: str = OutputMode.TAGS.value
    plain_extension: str = ".txt"
    dry_run: bool = True
    ignore_instrumental: bool = True
    force_rewrite: bool = False
    language: str = "auto"

    lrclib_enabled: bool = True
    genius_enabled: bool = True
    genius_token: str = ""
    musixmatch_enabled: bool = True
    musixmatch_api_key: str = ""
    lyricsovh_enabled: bool = True

    request_delay: float = 0.5
    max_workers: int = 3
    timeout: float = 15.0
    retries: int = 3

    def validate(self) -> None:
        if self.output_mode not in {mode.value for mode in OutputMode}:
            self.output_mode = OutputMode.TAGS.value
        if self.language not in ("auto", "fr", "en"):
            self.language = "auto"
        if self.plain_extension not in (".txt", ".lrc"):
            self.plain_extension = ".txt"
        self.request_delay = min(max(self.request_delay, 0.0), 10.0)
        self.max_workers = min(max(self.max_workers, 1), 8)
        self.timeout = min(max(self.timeout, 3.0), 120.0)
        self.retries = min(max(self.retries, 0), 6)
        self.genius_token = self.genius_token.strip()
        self.musixmatch_api_key = self.musixmatch_api_key.strip()

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        path = path or config_path()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()

        defaults = cls()
        values = {}
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            default = getattr(defaults, f.name)
            if isinstance(default, bool):
                if isinstance(value, bool):
                    values[f.name] = value
            elif isinstance(default, (int, float)):
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    values[f.name] = type(default)(value)
            elif isinstance(default, str):
                if isinstance(value, str):
                    values[f.name] = value
            elif isinstance(default, list):
                if isinstance(value, list) and all(isinstance(item, str) for item in value):
                    values[f.name] = list(value)

        config = cls(**values)
        config.validate()
        return config

    def save(self, path: Path | None = None) -> None:
        path = path or config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
