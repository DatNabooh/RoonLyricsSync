from __future__ import annotations

import html
import os
import subprocess

from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
)

from core.i18n import tr
from ui.table_model import TrackRow


def _text_view(text: str) -> QPlainTextEdit:
    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setFont(QFont("Consolas", 10))
    view.setPlainText(text or tr("(aucune parole)"))
    return view


class LyricsPreviewDialog(QDialog):
    def __init__(self, row: TrackRow, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Aperçu des paroles"))
        self.resize(1000, 640)
        self._row = row
        track = row.track
        outcome = row.outcome

        layout = QVBoxLayout(self)
        header = QLabel(
            f"<b>{html.escape(track.search_artist or '?')} — {html.escape(track.title or '?')}</b>"
            f"<br><span style='color:#8e949c'>{html.escape(track.path)}</span>"
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        details = QLabel(tr("Résultat : {found}    ·    Action : {action}", found=row.found, action=row.action))
        details.setObjectName("muted")
        details.setWordWrap(True)
        layout.addWidget(details)

        current_box = QGroupBox(tr("Paroles actuelles"))
        current_layout = QVBoxLayout(current_box)
        current_tabs = QTabWidget()
        current_tabs.addTab(_text_view(track.tag_lyrics), tr("Tags"))
        if track.sidecar_path:
            current_tabs.addTab(_text_view(track.sidecar_lyrics), os.path.basename(track.sidecar_path))
        current_layout.addWidget(current_tabs)

        provider = f" — {outcome.provider}" if outcome and outcome.provider else ""
        new_box = QGroupBox(tr("Paroles trouvées") + provider)
        new_layout = QVBoxLayout(new_box)
        self._new_view = _text_view(outcome.lyrics if outcome else "")
        new_layout.addWidget(self._new_view)

        splitter = QSplitter()
        splitter.addWidget(current_box)
        splitter.addWidget(new_box)
        splitter.setSizes([500, 500])
        layout.addWidget(splitter, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(tr("Fermer"))
        open_button = QPushButton(tr("Ouvrir l'emplacement"))
        open_button.clicked.connect(self._open_location)
        copy_button = QPushButton(tr("Copier les paroles trouvées"))
        copy_button.setEnabled(bool(outcome and outcome.lyrics))
        copy_button.clicked.connect(self._copy_lyrics)
        buttons.addButton(open_button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.addButton(copy_button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _open_location(self):
        path = os.path.normpath(self._row.track.path)
        # Un chemin Windows ne peut pas contenir de guillemet : la commande reste sûre.
        subprocess.Popen(f'explorer /select,"{path}"')

    def _copy_lyrics(self):
        if self._row.outcome and self._row.outcome.lyrics:
            QGuiApplication.clipboard().setText(self._row.outcome.lyrics)
