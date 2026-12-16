from __future__ import annotations

import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core import APP_NAME
from core.config import AppConfig, config_dir, config_path
from core.i18n import tr

LANGUAGES = [
    ("Automatique (langue du système)", "auto"),
    ("Français", "fr"),
    ("English", "en"),
]


def _info(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    label.setOpenExternalLinks(True)
    return label


class SecretField(QWidget):
    def __init__(self, placeholder: str, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.toggle = QPushButton(tr("Afficher"))
        self.toggle.setCheckable(True)
        self.toggle.toggled.connect(self._on_toggled)
        layout.addWidget(self.edit, 1)
        layout.addWidget(self.toggle)

    def _on_toggled(self, checked: bool):
        self.edit.setEchoMode(QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password)
        self.toggle.setText(tr("Masquer") if checked else tr("Afficher"))

    def text(self) -> str:
        return self.edit.text().strip()

    def setText(self, value: str):
        self.edit.setText(value)


class SettingsTab(QWidget):
    config_saved = Signal()

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self._build_ui()
        self.load_from_config()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)

        lrclib_box = QGroupBox(tr("LRCLIB — source prioritaire"))
        lrclib_layout = QVBoxLayout(lrclib_box)
        self.lrclib_check = QCheckBox(tr("Activer LRCLIB"))
        lrclib_layout.addWidget(self.lrclib_check)
        lrclib_layout.addWidget(_info(tr(
            "Base ouverte de paroles synchronisées et brutes, sans clé API. "
            "Correspondance par artiste, titre, album et durée (tolérance ±3 s)."
        )))
        lrclib_layout.addStretch()

        genius_box = QGroupBox(tr("Genius — paroles brutes"))
        genius_layout = QVBoxLayout(genius_box)
        self.genius_check = QCheckBox(tr("Activer Genius"))
        self.genius_token = SecretField("Client Access Token")
        genius_layout.addWidget(self.genius_check)
        genius_layout.addWidget(self.genius_token)
        genius_layout.addWidget(_info(tr(
            "Jeton gratuit à créer sur "
            "<a href='https://genius.com/api-clients'>genius.com/api-clients</a>. "
            "Sans jeton, Genius est ignoré."
        )))
        genius_layout.addStretch()

        musixmatch_box = QGroupBox(tr("Musixmatch — synchronisées ou brutes selon la clé"))
        musixmatch_layout = QVBoxLayout(musixmatch_box)
        self.musixmatch_check = QCheckBox(tr("Activer Musixmatch"))
        self.musixmatch_key = SecretField(tr("Clé API"))
        musixmatch_layout.addWidget(self.musixmatch_check)
        musixmatch_layout.addWidget(self.musixmatch_key)
        musixmatch_layout.addWidget(_info(tr(
            "Clé à obtenir sur <a href='https://developer.musixmatch.com'>developer.musixmatch.com</a>. "
            "Attention : le forfait gratuit ne renvoie en général qu'une partie (30 %) des paroles brutes "
            "et aucune version synchronisée."
        )))
        musixmatch_layout.addStretch()

        ovh_box = QGroupBox(tr("Lyrics.ovh — repli paroles brutes"))
        ovh_layout = QVBoxLayout(ovh_box)
        self.lyricsovh_check = QCheckBox(tr("Activer Lyrics.ovh"))
        ovh_layout.addWidget(self.lyricsovh_check)
        ovh_layout.addWidget(_info(tr("Gratuit, sans clé API. Utilisé en dernier recours pour les paroles brutes.")))
        ovh_layout.addStretch()

        network_box = QGroupBox(tr("Réseau et performances"))
        network_form = QFormLayout(network_box)
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.0, 10.0)
        self.delay_spin.setSingleStep(0.1)
        self.delay_spin.setDecimals(1)
        self.delay_spin.setSuffix(" s")
        self.workers_spin = QSpinBox()
        self.workers_spin.setRange(1, 8)
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(3, 120)
        self.timeout_spin.setSuffix(" s")
        self.retries_spin = QSpinBox()
        self.retries_spin.setRange(0, 6)
        for spin in (self.delay_spin, self.workers_spin, self.timeout_spin, self.retries_spin):
            spin.setMaximumWidth(140)
            spin.setToolTip(tr("Molette de la souris ou flèches du clavier pour ajuster"))
        network_form.addRow(tr("Délai entre requêtes (par source) :"), self.delay_spin)
        network_form.addRow(tr("Pistes traitées en parallèle :"), self.workers_spin)
        network_form.addRow(tr("Délai d'expiration :"), self.timeout_spin)
        network_form.addRow(tr("Nouvelles tentatives :"), self.retries_spin)
        network_form.addRow(_info(tr(
            "Le délai s'applique entre deux requêtes vers une même source, tous threads confondus. "
            "Les réponses HTTP 429 (Retry-After) et 5xx sont automatiquement retentées."
        )))

        interface_box = QGroupBox(tr("Interface"))
        interface_form = QFormLayout(interface_box)
        self.language_combo = QComboBox()
        for label, value in LANGUAGES:
            self.language_combo.addItem(tr(label), value)
        self.language_combo.setMaximumWidth(280)
        interface_form.addRow(tr("Langue :"), self.language_combo)
        interface_form.addRow(_info(tr("Le changement de langue s'applique au prochain démarrage.")))

        grid.addWidget(lrclib_box, 0, 0)
        grid.addWidget(genius_box, 0, 1)
        grid.addWidget(musixmatch_box, 1, 0)
        grid.addWidget(ovh_box, 1, 1)
        grid.addWidget(network_box, 2, 0)
        grid.addWidget(interface_box, 2, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        root.addStretch()

        bottom = QHBoxLayout()
        path_label = _info(tr("Fichier de configuration : {path}", path=config_path()))
        open_button = QPushButton(tr("Ouvrir le dossier"))
        open_button.clicked.connect(self._open_config_dir)
        revert_button = QPushButton(tr("Annuler les modifications"))
        revert_button.clicked.connect(self.load_from_config)
        save_button = QPushButton(tr("Enregistrer"))
        save_button.setObjectName("primary")
        save_button.clicked.connect(self.save)
        bottom.addWidget(path_label, 1)
        bottom.addWidget(open_button)
        bottom.addWidget(revert_button)
        bottom.addWidget(save_button)
        root.addLayout(bottom)

    def load_from_config(self):
        c = self.config
        self.lrclib_check.setChecked(c.lrclib_enabled)
        self.genius_check.setChecked(c.genius_enabled)
        self.genius_token.setText(c.genius_token)
        self.musixmatch_check.setChecked(c.musixmatch_enabled)
        self.musixmatch_key.setText(c.musixmatch_api_key)
        self.lyricsovh_check.setChecked(c.lyricsovh_enabled)
        self.delay_spin.setValue(c.request_delay)
        self.workers_spin.setValue(c.max_workers)
        self.timeout_spin.setValue(int(c.timeout))
        self.retries_spin.setValue(c.retries)
        self.language_combo.setCurrentIndex(max(self.language_combo.findData(c.language), 0))

    def save(self):
        c = self.config
        c.lrclib_enabled = self.lrclib_check.isChecked()
        c.genius_enabled = self.genius_check.isChecked()
        c.genius_token = self.genius_token.text()
        c.musixmatch_enabled = self.musixmatch_check.isChecked()
        c.musixmatch_api_key = self.musixmatch_key.text()
        c.lyricsovh_enabled = self.lyricsovh_check.isChecked()
        c.request_delay = self.delay_spin.value()
        c.max_workers = self.workers_spin.value()
        c.timeout = float(self.timeout_spin.value())
        c.retries = self.retries_spin.value()
        previous_language = c.language
        c.language = self.language_combo.currentData()
        c.validate()
        try:
            c.save()
        except OSError as exc:
            QMessageBox.critical(self, APP_NAME, tr("Impossible d'enregistrer la configuration :\n{error}", error=exc))
            return
        self.config_saved.emit()
        if c.language != previous_language:
            QMessageBox.information(
                self, APP_NAME, tr("La nouvelle langue sera appliquée au prochain démarrage de l'application.")
            )

    def _open_config_dir(self):
        directory = config_dir()
        directory.mkdir(parents=True, exist_ok=True)
        os.startfile(directory)
