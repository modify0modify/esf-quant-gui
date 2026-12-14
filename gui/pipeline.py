"""Pipeline runner view — execute the full quant pipeline with stdout capture."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QProgressBar, QGroupBox, QCheckBox, QFrame,
    QScrollArea
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QTextCursor

from .config_loader import PipelineRunner, PipelineResult


class _PipelineThread(QThread):
    """Worker thread that runs the pipeline and emits signals."""

    output_line = pyqtSignal(str)
    finished = pyqtSignal(object)  # PipelineResult

    def __init__(self, refresh: bool = False, no_charts: bool = False):
        super().__init__()
        self.refresh = refresh
        self.no_charts = no_charts

    def run(self):
        def on_output(text):
            self.output_line.emit(text)

        def on_done(result):
            self.finished.emit(result)

        runner = PipelineRunner(on_output, on_done, self.refresh, self.no_charts)
        runner.run()


class _MonitorThread(QThread):
    """Worker thread that runs the monitor."""

    output_line = pyqtSignal(str)
    finished = pyqtSignal(str)

    def run(self):
        import sys, io, config as C

        buf = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buf
        try:
            import monitor
            monitor.main()
            success = True
            msg = buf.getvalue()
        except Exception as e:
            import traceback
            msg = f"Monitor failed: {e}\n{traceback.format_exc()}"
            success = False
        finally:
            sys.stdout = old_stdout
        self.output_line.emit(buf.getvalue())
        self.finished.emit("Monitor completed." if success else msg)


class PipelineView(QWidget):
    """Pipeline tab — run controls, live output, progress."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        header = QLabel("Pipeline")
        header.setStyleSheet("font-size: 18px; font-weight: 600; color: #e8eaed;")
        layout.addWidget(header)

        # Controls
        controls = QHBoxLayout()

        self.run_btn = QPushButton("▶ Run Full Pipeline")
        self.run_btn.setObjectName("primary")
        self.run_btn.setMinimumHeight(36)
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.clicked.connect(self._run_pipeline)
        controls.addWidget(self.run_btn)

        self.monitor_btn = QPushButton("▶ Run Daily Monitor")
        self.monitor_btn.setMinimumHeight(36)
        self.monitor_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.monitor_btn.clicked.connect(self._run_monitor)
        controls.addWidget(self.monitor_btn)

        self.refresh_cb = QCheckBox("Refresh data")
        self.refresh_cb.setToolTip("Force fresh data download (--refresh)")
        controls.addWidget(self.refresh_cb)

        self.no_charts_cb = QCheckBox("Skip charts")
        self.no_charts_cb.setToolTip("Skip PNG chart generation (--no-charts)")
        controls.addWidget(self.no_charts_cb)

        self.clear_btn = QPushButton("Clear Output")
        self.clear_btn.clicked.connect(self._clear_output)
        controls.addWidget(self.clear_btn)

        controls.addStretch()
        layout.addLayout(controls)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # Indeterminate while running
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # Output area
        output_group = QGroupBox("Output")
        output_layout = QVBoxLayout(output_group)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(QFont("JetBrains Mono", 10))
        self.output.setStyleSheet("""
            QTextEdit {
                background: #1a1d23;
                color: #e8eaed;
                border: 1px solid #2d3036;
                border-radius: 4px;
                padding: 8px;
            }
        """)
        output_layout.addWidget(self.output)

        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("color: #60646c; font-size: 11px;")
        output_layout.addWidget(self.status_label)

        layout.addWidget(output_group)

        self._thread = None

    def _run_pipeline(self) -> None:
        if self._thread and self._thread.isRunning():
            self.output.append("Pipeline already running.\n")
            return

        self.output.clear()
        self.progress.setVisible(True)
        self.status_label.setText("Running pipeline...")
        self.run_btn.setEnabled(False)
        self.monitor_btn.setEnabled(False)

        self._thread = _PipelineThread(
            refresh=self.refresh_cb.isChecked(),
            no_charts=self.no_charts_cb.isChecked()
        )
        self._thread.output_line.connect(self._on_output)
        self._thread.finished.connect(self._on_finished)
        self._thread.start()

    def _run_monitor(self) -> None:
        if self._thread and self._thread.isRunning():
            self.output.append("Monitor already running.\n")
            return

        self.output.clear()
        self.progress.setVisible(True)
        self.status_label.setText("Running monitor...")
        self.run_btn.setEnabled(False)
        self.monitor_btn.setEnabled(False)

        self._thread = _MonitorThread()
        self._thread.output_line.connect(self._on_output)
        self._thread.finished.connect(self._on_monitor_done)
        self._thread.start()

    def _on_output(self, text: str) -> None:
        self.output.append(text)
        # Auto-scroll to bottom
        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.output.setTextCursor(cursor)

    def _on_finished(self, result: PipelineResult) -> None:
        self.progress.setVisible(False)
        self.run_btn.setEnabled(True)
        self.monitor_btn.setEnabled(True)

        if result.success:
            self.status_label.setText("Pipeline completed successfully.")
            self.status_label.setStyleSheet("color: #70c9a8; font-size: 11px;")
        else:
            self.status_label.setText("Pipeline failed. See output for details.")
            self.status_label.setStyleSheet("color: #e76f51; font-size: 11px;")

    def _on_monitor_done(self, msg: str) -> None:
        self.progress.setVisible(False)
        self.run_btn.setEnabled(True)
        self.monitor_btn.setEnabled(True)
        self.status_label.setText(msg)
        if "failed" in msg.lower():
            self.status_label.setStyleSheet("color: #e76f51; font-size: 11px;")
        else:
            self.status_label.setStyleSheet("color: #70c9a8; font-size: 11px;")

    def _clear_output(self) -> None:
        self.output.clear()
        self.status_label.setText("Ready")
        self.status_label.setStyleSheet("color: #60646c; font-size: 11px;")
