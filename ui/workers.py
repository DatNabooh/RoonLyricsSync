from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, QThread, Signal

from core.config import AppConfig
from core.i18n import tr
from core.models import ResultStatus, TrackInfo, TrackOutcome
from core.processor import process_track
from core.providers import HttpClient, LyricsProvider
from core.scanner import iter_audio_files, read_track


class ScanWorker(QThread):
    tracks_found = Signal(list)

    BATCH_SIZE = 50
    BATCH_INTERVAL = 0.25

    def __init__(self, roots: list[str], cancel: threading.Event, parent=None):
        super().__init__(parent)
        self.roots = roots
        self.cancel = cancel

    def run(self):
        batch: list[TrackInfo] = []
        last_emit = time.monotonic()
        for path in iter_audio_files(self.roots, self.cancel):
            if self.cancel.is_set():
                break
            batch.append(read_track(path))
            if len(batch) >= self.BATCH_SIZE or time.monotonic() - last_emit >= self.BATCH_INTERVAL:
                self.tracks_found.emit(batch)
                batch = []
                last_emit = time.monotonic()
        if batch:
            self.tracks_found.emit(batch)


@dataclass
class RunContext:
    config: AppConfig
    providers: list[LyricsProvider]
    http: HttpClient
    cancel: threading.Event


class TaskSignals(QObject):
    started = Signal(int)
    finished = Signal(int, object)


class TrackTask(QRunnable):
    def __init__(self, row: int, track: TrackInfo, context: RunContext, signals: TaskSignals):
        super().__init__()
        self.setAutoDelete(True)
        self.row = row
        self.track = track
        self.context = context
        self.signals = signals

    def run(self):
        context = self.context
        if context.cancel.is_set():
            outcome = TrackOutcome(ResultStatus.CANCELLED, "—", tr("Annulé"))
        else:
            self.signals.started.emit(self.row)
            try:
                outcome = process_track(self.track, context.config, context.providers, context.cancel)
            except Exception as exc:  # garde-fou : une piste ne doit jamais bloquer la file
                message = tr("Erreur inattendue ({error})", error=f"{type(exc).__name__}: {exc}")
                outcome = TrackOutcome(ResultStatus.ERROR, tr("Erreur"), message, reason=message)
        self.signals.finished.emit(self.row, outcome)
