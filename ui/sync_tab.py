from __future__ import annotations

import copy
import csv
import os
import threading
from collections import Counter
from datetime import datetime

from PySide6.QtCore import Qt, QThreadPool, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from core import APP_NAME
from core.config import AppConfig
from core.i18n import tr
from core.models import OutputMode, ResultStatus, TrackOutcome
from core.providers import HttpClient, build_providers
from ui.dialogs import LyricsPreviewDialog
from ui.table_model import (
    COL_ACTION,
    COL_ARTIST,
    COL_FILE,
    COL_FORMAT,
    COL_FOUND,
    COL_STATE,
    COL_TITLE,
    TrackFilterProxy,
    TrackTableModel,
)
from ui.workers import RunContext, ScanWorker, TaskSignals, TrackTask

OUTPUT_MODES = [
    ("Tags intégrés (recommandé pour Roon)", OutputMode.TAGS.value),
    ("Fichier externe (.lrc / .txt)", OutputMode.EXTERNAL.value),
    ("Les deux", OutputMode.BOTH.value),
]

FILTERS = [
    ("Tous", None),
    ("Écrits / simulés", {ResultStatus.SYNCED, ResultStatus.PLAIN}),
    ("Introuvables et erreurs", {ResultStatus.NOT_FOUND, ResultStatus.ERROR}),
    ("Ignorés", {ResultStatus.SKIPPED, ResultStatus.INSTRUMENTAL, ResultStatus.CANCELLED}),
]

EXPORT_STATUSES = {ResultStatus.NOT_FOUND, ResultStatus.ERROR}


class FolderListWidget(QListWidget):
    folders_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if not event.mimeData().hasUrls():
            super().dropEvent(event)
            return
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path and os.path.isdir(path):
                self.add_folder(path)
        event.acceptProposedAction()

    def add_folder(self, path: str) -> None:
        normalized = os.path.normpath(path)
        if normalized in self.folders():
            return
        self.addItem(normalized)
        self.folders_changed.emit()

    def remove_selected(self) -> None:
        for item in self.selectedItems():
            self.takeItem(self.row(item))
        self.folders_changed.emit()

    def clear_all(self) -> None:
        self.clear()
        self.folders_changed.emit()

    def folders(self) -> list[str]:
        return [self.item(i).text() for i in range(self.count())]

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.count() == 0:
            painter = QPainter(self.viewport())
            painter.setPen(self.palette().placeholderText().color())
            painter.drawText(
                self.viewport().rect(),
                Qt.AlignmentFlag.AlignCenter,
                tr("Glissez-déposez vos dossiers de musique ici"),
            )
            painter.end()


class SyncTab(QWidget):
    status_message = Signal(str)

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._cancel: threading.Event | None = None
        self._scan_worker: ScanWorker | None = None
        self._pool: QThreadPool | None = None
        self._context: RunContext | None = None
        self._process_after_scan = False
        self._total = 0
        self._done = 0
        self._counts: Counter = Counter()
        self._seen_warnings: set[str] = set()
        self._loading = True

        self._signals = TaskSignals(self)
        self._signals.started.connect(self._on_task_started)
        self._signals.finished.connect(self._on_task_finished)

        self._build_ui()
        self._load_options()
        self._set_running(False)
        self._update_counts()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)

        folders_box = QGroupBox(tr("Dossiers de la bibliothèque (analyse récursive)"))
        folders_layout = QVBoxLayout(folders_box)
        self.folder_list = FolderListWidget()
        self.folder_list.setMinimumHeight(96)
        self.folder_list.setMaximumHeight(140)
        folder_buttons = QHBoxLayout()
        self.add_folder_btn = QPushButton(tr("Ajouter un dossier…"))
        self.remove_folder_btn = QPushButton(tr("Retirer"))
        self.clear_folders_btn = QPushButton(tr("Vider"))
        folder_buttons.addWidget(self.add_folder_btn)
        folder_buttons.addWidget(self.remove_folder_btn)
        folder_buttons.addWidget(self.clear_folders_btn)
        folder_buttons.addStretch()
        folders_layout.addWidget(self.folder_list)
        folders_layout.addLayout(folder_buttons)

        options_box = QGroupBox(tr("Options"))
        options_form = QFormLayout(options_box)
        options_form.setVerticalSpacing(8)
        self.mode_combo = QComboBox()
        for label, value in OUTPUT_MODES:
            self.mode_combo.addItem(tr(label), value)
        self.plain_ext_combo = QComboBox()
        self.plain_ext_combo.addItem(".txt", ".txt")
        self.plain_ext_combo.addItem(".lrc", ".lrc")
        self.plain_ext_combo.setToolTip(tr("Extension des fichiers externes pour les paroles non synchronisées"))
        self.dry_run_check = QCheckBox(tr("Mode simulation (Dry Run) — aucun fichier modifié"))
        self.instrumental_check = QCheckBox(tr("Ignorer les pistes instrumentales"))
        self.force_check = QCheckBox(tr("Forcer la réécriture des paroles existantes"))
        self.force_check.setToolTip(
            tr("Les paroles synchronisées ne sont jamais remplacées par des paroles brutes.")
        )
        options_form.addRow(tr("Mode de sortie :"), self.mode_combo)
        options_form.addRow(tr("Fichier brut :"), self.plain_ext_combo)
        options_form.addRow(self.dry_run_check)
        options_form.addRow(self.instrumental_check)
        options_form.addRow(self.force_check)

        top.addWidget(folders_box, 3)
        top.addWidget(options_box, 2)
        root.addLayout(top)

        action_bar = QHBoxLayout()
        self.analyse_btn = QPushButton(tr("Analyser"))
        self.analyse_btn.setToolTip(tr("Scanner les dossiers et afficher l'état actuel, sans recherche en ligne"))
        self.start_btn = QPushButton()
        self.start_btn.setObjectName("primary")
        self.start_btn.setMinimumWidth(170)
        self.stop_btn = QPushButton(tr("Stop"))
        self.stop_btn.setObjectName("danger")
        self.progress = QProgressBar()
        self.progress.setFormat("%v / %m")
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        action_bar.addWidget(self.analyse_btn)
        action_bar.addWidget(self.start_btn)
        action_bar.addWidget(self.stop_btn)
        action_bar.addWidget(self.progress, 1)
        root.addLayout(action_bar)

        self.model = TrackTableModel(self)
        self.proxy = TrackFilterProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setStretchLastSection(True)
        header.setHighlightSections(False)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.table.setSortingEnabled(True)
        for column, width in (
            (COL_FILE, 260),
            (COL_ARTIST, 160),
            (COL_TITLE, 200),
            (COL_FORMAT, 64),
            (COL_STATE, 150),
            (COL_FOUND, 115),
            (COL_ACTION, 300),
        ):
            self.table.setColumnWidth(column, width)
        self.table.doubleClicked.connect(self._show_preview)
        self.table.setToolTip(tr("Double-cliquez sur une ligne pour comparer les paroles actuelles et trouvées"))

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.log.setPlaceholderText(tr("Journal"))

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(self.table)
        splitter.addWidget(self.log)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([520, 110])
        root.addWidget(splitter, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(QLabel(tr("Afficher :")))
        self.filter_combo = QComboBox()
        for label, _ in FILTERS:
            self.filter_combo.addItem(tr(label))
        bottom.addWidget(self.filter_combo)
        self.counts_label = QLabel()
        self.counts_label.setObjectName("muted")
        bottom.addSpacing(12)
        bottom.addWidget(self.counts_label, 1)
        self.export_csv_btn = QPushButton(tr("Exporter les introuvables (CSV)"))
        self.export_txt_btn = QPushButton(tr("Exporter (TXT)"))
        bottom.addWidget(self.export_csv_btn)
        bottom.addWidget(self.export_txt_btn)
        root.addLayout(bottom)

        self.add_folder_btn.clicked.connect(self._add_folder)
        self.remove_folder_btn.clicked.connect(self.folder_list.remove_selected)
        self.clear_folders_btn.clicked.connect(self.folder_list.clear_all)
        self.folder_list.folders_changed.connect(self._store_options)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self.plain_ext_combo.currentIndexChanged.connect(self._store_options)
        self.dry_run_check.toggled.connect(self._on_dry_run_toggled)
        self.instrumental_check.toggled.connect(self._store_options)
        self.force_check.toggled.connect(self._store_options)
        self.analyse_btn.clicked.connect(lambda: self._start(process=False))
        self.start_btn.clicked.connect(lambda: self._start(process=True))
        self.stop_btn.clicked.connect(self._stop)
        self.filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        self.export_csv_btn.clicked.connect(lambda: self._export("csv"))
        self.export_txt_btn.clicked.connect(lambda: self._export("txt"))

    # ------------------------------------------------------------- options
    def _load_options(self):
        # Widget signals fire while populating; storing then would overwrite the config with defaults.
        self._loading = True
        c = self.config
        folders = list(c.folders)
        output_mode, plain_extension = c.output_mode, c.plain_extension
        dry_run, ignore_instrumental = c.dry_run, c.ignore_instrumental
        force_rewrite = c.force_rewrite
        try:
            for folder in folders:
                self.folder_list.add_folder(folder)
            self.mode_combo.setCurrentIndex(max(self.mode_combo.findData(output_mode), 0))
            self.plain_ext_combo.setCurrentIndex(max(self.plain_ext_combo.findData(plain_extension), 0))
            self.dry_run_check.setChecked(dry_run)
            self.instrumental_check.setChecked(ignore_instrumental)
            self.force_check.setChecked(force_rewrite)
        finally:
            self._loading = False
        self._on_mode_changed()
        self._on_dry_run_toggled(dry_run)

    def _store_options(self):
        if self._loading:
            return
        c = self.config
        c.folders = self.folder_list.folders()
        c.output_mode = self.mode_combo.currentData()
        c.plain_extension = self.plain_ext_combo.currentData()
        c.dry_run = self.dry_run_check.isChecked()
        c.ignore_instrumental = self.instrumental_check.isChecked()
        c.force_rewrite = self.force_check.isChecked()

    def _save_config(self):
        try:
            self.config.save()
        except OSError as exc:
            self._log(tr("Impossible d'enregistrer la configuration : {error}", error=exc))

    def _on_mode_changed(self):
        self.plain_ext_combo.setEnabled(
            not self.is_running() and self.mode_combo.currentData() != OutputMode.TAGS.value
        )
        self._store_options()

    def _on_dry_run_toggled(self, checked: bool):
        self.start_btn.setText(tr("Lancer la simulation") if checked else tr("Lancer et écrire"))
        self._store_options()

    def _on_filter_changed(self, index: int):
        self.proxy.set_statuses(FILTERS[index][1])

    def _add_folder(self):
        start = self.folder_list.folders()[-1] if self.folder_list.count() else os.path.expanduser("~")
        folder = QFileDialog.getExistingDirectory(self, tr("Choisir un dossier de musique"), start)
        if folder:
            self.folder_list.add_folder(folder)

    # ----------------------------------------------------------------- run
    def is_running(self) -> bool:
        return self._scan_worker is not None or self._context is not None

    def _set_running(self, running: bool):
        for widget in (
            self.analyse_btn,
            self.start_btn,
            self.add_folder_btn,
            self.remove_folder_btn,
            self.clear_folders_btn,
            self.folder_list,
            self.mode_combo,
            self.dry_run_check,
            self.instrumental_check,
            self.force_check,
            self.export_csv_btn,
            self.export_txt_btn,
        ):
            widget.setEnabled(not running)
        self.plain_ext_combo.setEnabled(
            not running and self.mode_combo.currentData() != OutputMode.TAGS.value
        )
        self.stop_btn.setEnabled(running)

    def _log(self, message: str):
        self.log.appendPlainText(f"[{datetime.now():%H:%M:%S}] {message}")

    def _start(self, process: bool):
        if self.is_running():
            return
        self._store_options()
        folders = self.config.folders
        if not folders:
            QMessageBox.information(self, APP_NAME, tr("Ajoutez au moins un dossier à analyser."))
            return
        existing = [folder for folder in folders if os.path.isdir(folder)]
        for folder in folders:
            if folder not in existing:
                self._log(tr("Dossier introuvable, ignoré : {path}", path=folder))
        if not existing:
            QMessageBox.warning(self, APP_NAME, tr("Aucun des dossiers sélectionnés n'est accessible."))
            return

        if process:
            active = [p.name for p in build_providers(self.config, None) if p.is_active()]
            if not active:
                QMessageBox.warning(
                    self, APP_NAME, tr("Aucune source de paroles active. Vérifiez l'onglet Paramètres.")
                )
                return
            if not self.config.dry_run:
                message = tr(
                    "Le mode simulation est désactivé : les fichiers audio et/ou les fichiers externes "
                    "seront modifiés.\n\nContinuer ?"
                )
                if self.config.force_rewrite:
                    message = tr("La réécriture forcée est activée : les paroles existantes seront remplacées.") \
                        + "\n\n" + message
                answer = QMessageBox.question(self, APP_NAME, message)
                if answer != QMessageBox.StandardButton.Yes:
                    return

        self._save_config()
        self.model.clear()
        self._counts = Counter()
        self._seen_warnings = set()
        self._total = 0
        self._done = 0
        self._update_counts()
        self._cancel = threading.Event()
        self._process_after_scan = process

        self._log(tr("Analyse de {count} dossier(s)…", count=len(existing)))
        self.progress.setRange(0, 0)
        self._scan_worker = ScanWorker(existing, self._cancel, self)
        self._scan_worker.tracks_found.connect(self._on_tracks_found)
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._set_running(True)
        self.status_message.emit(tr("Analyse des dossiers…"))
        self._scan_worker.start()

    def _on_tracks_found(self, tracks: list):
        self.model.add_tracks(tracks)
        self.counts_label.setText(tr("Fichiers trouvés : {count}", count=self.model.rowCount()))

    def _on_scan_finished(self):
        worker = self._scan_worker
        self._scan_worker = None
        if worker is not None:
            worker.deleteLater()

        count = self.model.rowCount()
        self._log(tr("{count} fichier(s) audio trouvé(s).", count=count))
        if self._cancel is not None and self._cancel.is_set():
            self._finish(tr("Analyse interrompue."))
            return
        if not self._process_after_scan:
            self.model.mark_all_analysed()
            self._finish(tr("Analyse terminée : {count} fichier(s).", count=count))
            return
        if count == 0:
            self._finish(tr("Aucun fichier audio trouvé."))
            return

        config = copy.deepcopy(self.config)
        http = HttpClient(config.timeout, config.retries)
        providers = build_providers(config, http)
        self._context = RunContext(config, providers, http, self._cancel)
        self._total = count
        self._done = 0
        self.progress.setRange(0, count)
        self.progress.setValue(0)

        mode = tr("simulation") if config.dry_run else tr("écriture")
        sources = ", ".join(p.name for p in providers if p.is_active())
        self._log(
            tr(
                "Recherche des paroles ({mode}) — sources : {sources} — {threads} thread(s)",
                mode=mode,
                sources=sources,
                threads=config.max_workers,
            )
        )
        self.status_message.emit(tr("Recherche des paroles…"))

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(config.max_workers)
        for row, track in enumerate(self.model.tracks()):
            self._pool.start(TrackTask(row, track, self._context, self._signals))

    def _on_task_started(self, row: int):
        self.model.set_running(row)

    def _on_task_finished(self, row: int, outcome: TrackOutcome):
        self.model.set_outcome(row, outcome)
        self._done += 1
        self._counts[outcome.status] += 1
        for warning in outcome.warnings:
            if warning not in self._seen_warnings:
                self._seen_warnings.add(warning)
                self._log(tr("Avertissement : {message}", message=warning))
        if outcome.status == ResultStatus.ERROR:
            self._log(tr("Erreur — {path} : {reason}", path=self.model.row(row).track.path, reason=outcome.reason))
        self.progress.setValue(self._done)
        self._update_counts()
        if self._done >= self._total:
            if self._cancel is not None and self._cancel.is_set():
                processed = self._total - self._counts[ResultStatus.CANCELLED]
                self._finish(
                    tr("Traitement interrompu : {done} / {total} piste(s) traitée(s).", done=processed, total=self._total)
                )
            else:
                if self._context and self._context.config.dry_run:
                    self._finish(tr("Traitement simulé : {total} piste(s).", total=self._total))
                else:
                    self._finish(tr("Traitement terminé : {total} piste(s).", total=self._total))

    def _finish(self, message: str):
        if self._context is not None:
            self._context.http.close()
            self._context = None
        if self._pool is not None:
            self._pool.deleteLater()
            self._pool = None
        if self.progress.maximum() == 0:
            self.progress.setRange(0, max(1, self.model.rowCount()))
            self.progress.setValue(self.model.rowCount())
        self._set_running(False)
        self._update_counts()
        self._log(message)
        self.status_message.emit(message)

    def _stop(self):
        if self._cancel is not None and not self._cancel.is_set():
            self._cancel.set()
            self.stop_btn.setEnabled(False)
            self._log(tr("Arrêt demandé… les requêtes en cours se terminent."))
            self.status_message.emit(tr("Arrêt en cours…"))

    def shutdown(self):
        self._store_options()
        self._save_config()
        if self._cancel is not None:
            self._cancel.set()
        if self._scan_worker is not None:
            self._scan_worker.wait(5000)
        if self._pool is not None:
            self._pool.waitForDone(15000)
        if self._context is not None:
            self._context.http.close()
            self._context = None

    def _update_counts(self):
        c = self._counts
        if not sum(c.values()):
            total = self.model.rowCount()
            self.counts_label.setText(tr("{count} fichier(s)", count=total) if total else "")
            return
        text = tr(
            "Sync : {synced}  ·  Brut : {plain}  ·  Instrumental : {instrumental}  ·  "
            "Ignorés : {skipped}  ·  Introuvables : {not_found}  ·  Erreurs : {errors}",
            synced=c[ResultStatus.SYNCED],
            plain=c[ResultStatus.PLAIN],
            instrumental=c[ResultStatus.INSTRUMENTAL],
            skipped=c[ResultStatus.SKIPPED],
            not_found=c[ResultStatus.NOT_FOUND],
            errors=c[ResultStatus.ERROR],
        )
        if c[ResultStatus.CANCELLED]:
            text += tr("  ·  Annulés : {count}", count=c[ResultStatus.CANCELLED])
        self.counts_label.setText(text)

    # ------------------------------------------------------ preview/export
    def _show_preview(self, proxy_index):
        source_index = self.proxy.mapToSource(proxy_index)
        if not source_index.isValid():
            return
        LyricsPreviewDialog(self.model.row(source_index.row()), self).exec()

    def _export(self, kind: str):
        rows = self.model.rows_with_status(EXPORT_STATUSES)
        if not rows:
            QMessageBox.information(self, APP_NAME, tr("Aucun titre introuvable ou en erreur à exporter."))
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        default_path = os.path.join(
            os.path.expanduser("~"), tr("RoonLyricsSync_introuvables_{stamp}.{ext}", stamp=stamp, ext=kind)
        )
        file_filter = tr("Fichier CSV (*.csv)") if kind == "csv" else tr("Fichier texte (*.txt)")
        path, _ = QFileDialog.getSaveFileName(self, tr("Exporter les introuvables"), default_path, file_filter)
        if not path:
            return

        records = []
        for row in rows:
            track = row.track
            reason = (row.outcome.reason or row.outcome.action) if row.outcome else row.action
            records.append([track.path, track.search_artist, track.album, track.title, reason])

        headers = [tr("Chemin"), tr("Artiste"), tr("Album"), tr("Titre"), tr("Raison")]
        try:
            if kind == "csv":
                with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                    writer = csv.writer(handle, delimiter=";")
                    writer.writerow(headers)
                    writer.writerows(records)
            else:
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write("\t".join(headers) + "\n")
                    for record in records:
                        handle.write("\t".join(value.replace("\t", " ").replace("\n", " ") for value in record))
                        handle.write("\n")
        except OSError as exc:
            QMessageBox.critical(self, APP_NAME, tr("Export impossible :\n{error}", error=exc))
            return
        self._log(tr("{count} entrée(s) exportée(s) vers {path}", count=len(records), path=path))
        self.status_message.emit(tr("Export enregistré : {path}", path=path))
