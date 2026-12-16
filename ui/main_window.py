from __future__ import annotations

from PySide6.QtWidgets import QMainWindow, QMessageBox, QTabWidget, QVBoxLayout, QWidget

from core import APP_NAME, APP_VERSION
from core.config import AppConfig
from core.i18n import tr
from ui.settings_tab import SettingsTab
from ui.sync_tab import SyncTab


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1320, 840)
        self.setMinimumSize(980, 620)

        self.sync_tab = SyncTab(config)
        self.settings_tab = SettingsTab(config)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.addTab(self.sync_tab, tr("Synchronisation"))
        self.tabs.addTab(self.settings_tab, tr("Paramètres"))

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 4)
        layout.addWidget(self.tabs)
        self.setCentralWidget(container)

        self.statusBar().showMessage(tr("Prêt"))
        self.sync_tab.status_message.connect(lambda message: self.statusBar().showMessage(message, 15000))
        self.settings_tab.config_saved.connect(
            lambda: self.statusBar().showMessage(tr("Paramètres enregistrés."), 6000)
        )

    def closeEvent(self, event):
        if self.sync_tab.is_running():
            answer = QMessageBox.question(
                self,
                APP_NAME,
                tr("Un traitement est en cours. Voulez-vous l'interrompre et quitter ?"),
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.sync_tab.shutdown()
        event.accept()
