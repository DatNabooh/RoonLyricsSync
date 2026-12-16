from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from core.models import ResultStatus

BG = "#1e1f22"
SURFACE = "#2b2d31"
PANE = "#232428"
BORDER = "#34363c"
TEXT = "#e3e5e8"
MUTED = "#8e949c"
ACCENT = "#4f8cff"

STATUS_COLORS = {
    ResultStatus.PENDING: "#8e949c",
    ResultStatus.RUNNING: "#d8c46a",
    ResultStatus.SYNCED: "#5cc98b",
    ResultStatus.PLAIN: "#6aa9ff",
    ResultStatus.INSTRUMENTAL: "#b39ddb",
    ResultStatus.SKIPPED: "#8e949c",
    ResultStatus.NOT_FOUND: "#e5a54b",
    ResultStatus.ERROR: "#ef6b6b",
    ResultStatus.CANCELLED: "#6b7078",
}

STYLESHEET = """
QMainWindow, QDialog { background: #1e1f22; }
QWidget { color: #e3e5e8; }
QTabWidget::pane { border: 1px solid #34363c; border-radius: 8px; background: #232428; top: -1px; }
QTabBar::tab { background: transparent; color: #8e949c; padding: 9px 20px; border: none;
               border-bottom: 2px solid transparent; font-weight: 600; }
QTabBar::tab:selected { color: #e3e5e8; border-bottom: 2px solid #4f8cff; }
QTabBar::tab:hover { color: #e3e5e8; }
QGroupBox { background: #2b2d31; border: 1px solid #34363c; border-radius: 8px; margin-top: 16px;
            padding: 14px 10px 10px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; color: #b5bac1; }
QLabel { background: transparent; font-weight: normal; }
QLabel#muted { color: #8e949c; }
QCheckBox { background: transparent; spacing: 8px; font-weight: normal; }
QPushButton { background: #383a40; border: 1px solid #44474e; border-radius: 6px; padding: 6px 14px;
              font-weight: normal; }
QPushButton:hover { background: #42454c; }
QPushButton:pressed { background: #2f3136; }
QPushButton:checked { background: #3d4a66; }
QPushButton:disabled { color: #6b7078; background: #2b2d31; border-color: #34363c; }
QPushButton#primary { background: #4f8cff; border-color: #4f8cff; color: #ffffff; font-weight: 600; }
QPushButton#primary:hover { background: #6a9dff; }
QPushButton#primary:disabled { background: #2f4466; border-color: #2f4466; color: #9fb3d6; }
QPushButton#danger { background: #4a2c2e; border-color: #6b3a3d; color: #f2b8b8; }
QPushButton#danger:hover { background: #5a3437; }
QPushButton#danger:disabled { background: #2b2d31; border-color: #34363c; color: #6b7078; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {
    background: #1e1f22; border: 1px solid #3c3f45; border-radius: 5px; padding: 4px 8px;
    selection-background-color: #4f8cff; font-weight: normal; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus {
    border-color: #4f8cff; }
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 0; border: none; }
QComboBox QAbstractItemView { background: #2b2d31; border: 1px solid #3c3f45;
                              selection-background-color: #3d5a99; }
QListWidget, QTableView { background: #1b1c1f; alternate-background-color: #202125;
    border: 1px solid #34363c; border-radius: 6px; selection-background-color: #2f4a7a;
    selection-color: #ffffff; font-weight: normal; }
QHeaderView::section { background: #2b2d31; color: #b5bac1; border: none;
    border-right: 1px solid #34363c; border-bottom: 1px solid #34363c; padding: 6px 8px; font-weight: 600; }
QProgressBar { background: #1e1f22; border: 1px solid #3c3f45; border-radius: 5px; text-align: center;
               min-height: 20px; }
QProgressBar::chunk { background: #4f8cff; border-radius: 4px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #43464d; border-radius: 5px; min-height: 30px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: #43464d; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QSplitter::handle { background: transparent; }
QStatusBar { background: #1a1b1e; color: #8e949c; }
QToolTip { background: #2b2d31; color: #e3e5e8; border: 1px solid #44474e; padding: 4px; }
QMenu { background: #2b2d31; border: 1px solid #3c3f45; }
QMenu::item:selected { background: #3d5a99; }
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle(QStyleFactory.create("Fusion"))

    palette = QPalette()
    role = QPalette.ColorRole
    palette.setColor(role.Window, QColor(BG))
    palette.setColor(role.WindowText, QColor(TEXT))
    palette.setColor(role.Base, QColor("#1b1c1f"))
    palette.setColor(role.AlternateBase, QColor("#202125"))
    palette.setColor(role.ToolTipBase, QColor(SURFACE))
    palette.setColor(role.ToolTipText, QColor(TEXT))
    palette.setColor(role.Text, QColor(TEXT))
    palette.setColor(role.Button, QColor("#383a40"))
    palette.setColor(role.ButtonText, QColor(TEXT))
    palette.setColor(role.BrightText, QColor("#ffffff"))
    palette.setColor(role.Highlight, QColor(ACCENT))
    palette.setColor(role.HighlightedText, QColor("#ffffff"))
    palette.setColor(role.Link, QColor("#7aa7ff"))
    palette.setColor(role.PlaceholderText, QColor(MUTED))
    disabled = QPalette.ColorGroup.Disabled
    palette.setColor(disabled, role.Text, QColor("#6b7078"))
    palette.setColor(disabled, role.ButtonText, QColor("#6b7078"))
    palette.setColor(disabled, role.WindowText, QColor("#6b7078"))
    app.setPalette(palette)

    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLESHEET)
