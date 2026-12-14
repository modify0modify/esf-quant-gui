"""Main application window with tab navigation."""

from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel,
    QHBoxLayout, QPushButton, QStatusBar, QMessageBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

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

        # Wire dashboard buttons to pipeline/monitor tabs
        self.tab_dashboard.set_run_callback(self._dashboard_run_pipeline)
        self.tab_dashboard.set_monitor_callback(self._dashboard_run_monitor)

    def _dashboard_run_pipeline(self) -> None:
        """Switch to Pipeline tab and trigger run."""
        self.tabs.setCurrentIndex(2)  # Pipeline tab
        # Copy refresh/no_charts state from dashboard
        self.tab_pipeline.refresh_cb.setChecked(
            self.tab_dashboard.refresh_cb.isChecked())
        self.tab_pipeline.no_charts_cb.setChecked(
            self.tab_dashboard.no_charts_cb.isChecked())
        self.tab_pipeline._run_pipeline()

    def _dashboard_run_monitor(self) -> None:
        """Switch to Monitor tab and trigger run."""
        self.tabs.setCurrentIndex(3)  # Monitor tab
        self.tab_monitor._run()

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
        font = QFont("JetBrains Mono", 11)
        self.status.setFont(font)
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
