"""Application entry point: QApplication setup with custom theme."""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from .window import MainWindow


def _setup_theme(app: QApplication) -> None:
    """Apply the design system colours and fonts."""
    # Font defaults
    font = QFont("IBM Plex Sans", 11)
    app.setFont(font)

    # Stylesheet (QSS) — minimal, colour-focused
    app.setStyleSheet("""
        QMainWindow { background: #1a1d23; }
        QWidget { color: #e8eaed; }
        QLabel { color: #e8eaed; border: none; }
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
            background: #2d3036;
            color: #e8eaed;
            border: 1px solid #3a3d44;
            border-radius: 4px;
            padding: 4px 8px;
            selection-background-color: #2a9d8f;
            selection-color: #fff;
        }
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
        QTextEdit:focus, QPlainTextEdit:focus {
            border-color: #2a9d8f;
        }
        QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
        QTextEdit:disabled, QPlainTextEdit:disabled {
            background: #23262b;
            color: #60646c;
        }
        QPushButton {
            background: #2d3036;
            color: #e8eaed;
            border: 1px solid #3a3d44;
            border-radius: 4px;
            padding: 6px 16px;
            min-height: 20px;
        }
        QPushButton:hover {
            background: #3a3d44;
            border-color: #2a9d8f;
        }
        QPushButton:pressed {
            background: #2a9d8f;
            color: #fff;
        }
        QPushButton:disabled {
            background: #23262b;
            color: #60646c;
            border-color: #2d3036;
        }
        QPushButton#primary {
            background: #2a9d8f;
            color: #fff;
            border: none;
        }
        QPushButton#primary:hover {
            background: #35b5a5;
        }
        QPushButton#danger {
            background: #e76f51;
            color: #fff;
            border: none;
        }
        QPushButton#danger:hover {
            background: #d35a3e;
        }
        QTabWidget::pane {
            background: #1a1d23;
            border: none;
        }
        QTabBar::tab {
            background: #23262b;
            color: #9ca0a8;
            padding: 8px 20px;
            border: none;
            border-right: 1px solid #2d3036;
            min-width: 100px;
        }
        QTabBar::tab:selected {
            background: #1a1d23;
            color: #e8eaed;
            border-bottom: 2px solid #2a9d8f;
        }
        QTabBar::tab:hover:!selected {
            background: #2d3036;
        }
        QTabBar::tab:disabled {
            color: #60646c;
        }
        QTabWidget::tab-bar {
            alignment: left;
        }
        QGroupBox {
            border: 1px solid #2d3036;
            border-radius: 4px;
            margin-top: 12px;
            padding: 16px 8px 8px 8px;
            font-weight: 500;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            padding: 0 8px;
            color: #9ca0a8;
        }
        QTableWidget, QTableView {
            background: #23262b;
            alternate-background-color: #1a1d23;
            border: 1px solid #2d3036;
            gridline-color: #2d3036;
            selection-background-color: #2a9d8f;
        }
        QHeaderView::section {
            background: #2d3036;
            color: #9ca0a8;
            border: none;
            border-right: 1px solid #3a3d44;
            border-bottom: 1px solid #3a3d44;
            padding: 4px 8px;
            font-weight: 600;
        }
        QScrollBar:vertical {
            background: #1a1d23;
            width: 10px;
        }
        QScrollBar::handle:vertical {
            background: #3a3d44;
            border-radius: 5px;
            min-height: 20px;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
        }
        QScrollBar:horizontal {
            background: #1a1d23;
            height: 10px;
        }
        QScrollBar::handle:horizontal {
            background: #3a3d44;
            border-radius: 5px;
            min-width: 20px;
        }
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0;
        }
        QProgressBar {
            background: #2d3036;
            border: none;
            border-radius: 4px;
            height: 16px;
            text-align: center;
        }
        QProgressBar::chunk {
            background: #2a9d8f;
            border-radius: 4px;
        }
        QCheckBox {
            spacing: 8px;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            border: 1px solid #3a3d44;
            border-radius: 2px;
            background: #2d3036;
        }
        QCheckBox::indicator:checked {
            background: #2a9d8f;
            border-color: #2a9d8f;
        }
        QSplitter::handle {
            background: #2d3036;
            width: 1px;
        }
        QMenu {
            background: #23262b;
            border: 1px solid #3a3d44;
        }
        QMenu::item {
            padding: 6px 20px;
        }
        QMenu::item:selected {
            background: #2d3036;
        }
        QToolTip {
            background: #2d3036;
            color: #e8eaed;
            border: 1px solid #3a3d44;
            padding: 4px 8px;
            font-size: 11px;
        }
    """)


def run() -> None:
    """Create and show the main window."""
    app = QApplication(sys.argv)
    app.setApplicationName("ESF Quant System")
    app.setOrganizationName("ESF")
    _setup_theme(app)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
