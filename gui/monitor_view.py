"""Monitor view — daily P&L, sleeve drift, per-holding status, GARCH alerts."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
    QTextEdit, QFrame, QProgressBar
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont


class _MonitorWorker(QThread):
    """Background thread for monitor runs."""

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
        except Exception as e:
            import traceback
            print(f"Error: {e}\n{traceback.format_exc()}")
        finally:
            sys.stdout = old_stdout
        self.output_line.emit(buf.getvalue())
        self.finished.emit(buf.getvalue())


class MonitorView(QWidget):
    """Monitor tab — daily monitoring display."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Daily Monitor")
        title.setStyleSheet("font-size: 18px; font-weight: 600; color: #e8eaed;")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.run_btn = QPushButton("▶ Run Monitor")
        self.run_btn.setObjectName("primary")
        self.run_btn.setMinimumHeight(36)
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.clicked.connect(self._run)
        header_layout.addWidget(self.run_btn)

        layout.addWidget(header)

        # Progress
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        # Output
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
        layout.addWidget(self.output)

        self._worker = None

    def _run(self) -> None:
        if self._worker and self._worker.isRunning():
            return

        self.output.clear()
        self.progress.setVisible(True)
        self.run_btn.setEnabled(False)

        self._worker = _MonitorWorker()
        self._worker.output_line.connect(self._on_output)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_output(self, text: str) -> None:
        self.output.append(text)

    def _on_done(self, text: str) -> None:
        self.progress.setVisible(False)
        self.run_btn.setEnabled(True)
