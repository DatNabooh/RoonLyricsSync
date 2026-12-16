import os
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from core import APP_NAME, APP_VERSION
from core.config import AppConfig
from core.i18n import set_language
from ui.main_window import MainWindow
from ui.theme import apply_theme


def resource_path(relative: str) -> str:
    # PyInstaller extrait les données dans sys._MEIPASS ; en développement, on part du dossier du script.
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def resolve_language(setting: str) -> str:
    if setting in ("fr", "en"):
        return setting
    return "fr" if QLocale.system().language() == QLocale.Language.French else "en"


def _set_windows_app_id() -> None:
    # Sans identifiant explicite, Windows affiche l'icône de python.exe dans la barre des tâches.
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_NAME}.{APP_VERSION}")
        except (AttributeError, OSError):
            pass


def main() -> int:
    _set_windows_app_id()
    config = AppConfig.load()
    language = resolve_language(config.language)
    set_language(language)
    QLocale.setDefault(QLocale(QLocale.Language.French if language == "fr" else QLocale.Language.English))

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_NAME)
    app.setWindowIcon(QIcon(resource_path(os.path.join("assets", "icon.ico"))))
    apply_theme(app)

    if language == "fr":
        translator = QTranslator(app)
        if translator.load(QLocale(QLocale.Language.French), "qtbase", "_",
                           QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(translator)

    window = MainWindow(config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
