"""Main application window with tab navigation."""

from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel,
    QHBoxLayout, QPushButton, QStatusBar, QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from .dashboard import DashboardView
from .config_editor import ConfigEditorView
from .pipeline import PipelineView
from .monitor_view import MonitorView
from .outputs_view import OutputsView


class MainWindow(QMainWindow):
    """Top-level application window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ESF Quant System")
        self.setMinimumSize(1280, 800)
        self.resize(1440, 900)

        self._setup_ui()
        self._setup_status_bar()

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Tab bar
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(False)

        self.tab_dashboard = DashboardView()
        self.tab_config = ConfigEditorView()
        self.tab_pipeline = PipelineView()
        self.tab_monitor = MonitorView()
        self.tab_outputs = OutputsView()

        self.tabs.addTab(self.tab_dashboard, "Dashboard")
        self.tabs.addTab(self.tab_config, "Configuration")
        self.tabs.addTab(self.tab_pipeline, "Pipeline")
        self.tabs.addTab(self.tab_monitor, "Monitor")
        self.tabs.addTab(self.tab_outputs, "Outputs")

        self.tabs.currentChanged.connect(self._on_tab_changed)

        layout.addWidget(self.tabs)

    def _setup_status_bar(self) -> None:
        self.status = QStatusBar()
        self.status.setStyleSheet("""
            QStatusBar {
                background: #23262b;
                color: #9ca0a8;
                border-top: 1px solid #2d3036;
                font-size: 11px;
                padding: 2px 8px;
            }
        """)
        self.status.showMessage("Ready")
        self.setStatusBar(self.status)

    def _on_tab_changed(self, index: int) -> None:
        """Refresh active tab content when switched to."""
        if index == 4:  # Outputs
            self.tab_outputs.refresh()
