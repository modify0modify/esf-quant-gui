"""Outputs viewer — browse pipeline results, trade tickets, risk reports, charts."""

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget,
    QGroupBox, QTextEdit, QFileDialog, QMessageBox, QFrame,
    QScrollArea
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap

from .config_loader import get_config_value


class OutputsView(QWidget):
    """Outputs tab — view pipeline results."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Outputs")
        title.setStyleSheet("font-size: 18px; font-weight: 600; color: #e8eaed;")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh)
        header_layout.addWidget(self.refresh_btn)

        self.open_btn = QPushButton("Open Folder")
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_folder)
        header_layout.addWidget(self.open_btn)

        layout.addWidget(header)

        # File list + preview
        self.file_tabs = QTabWidget()
        layout.addWidget(self.file_tabs)

        self._loaded = False

    def refresh(self) -> None:
        """Reload output files from the outputs directory."""
        out_dir = Path(get_config_value("OUT_DIR"))
        if not out_dir.exists():
            self.file_tabs.clear()
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            lbl = QLabel("No output files found. Run the pipeline first.")
            lbl.setStyleSheet("color: #60646c; padding: 40px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tab_layout.addWidget(lbl)
            self.file_tabs.addTab(tab, "No Outputs")
            return

        csv_files = sorted(out_dir.glob("*.csv"))
        if not csv_files:
            if self.file_tabs.count() == 0:
                tab = QWidget()
                tab_layout = QVBoxLayout(tab)
                lbl = QLabel("No CSV output files found.")
                lbl.setStyleSheet("color: #60646c; padding: 40px;")
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tab_layout.addWidget(lbl)
                self.file_tabs.addTab(tab, "No Files")
            return

        self.file_tabs.clear()

        # Show PNG charts first
        png_files = sorted(out_dir.glob("*.png"))
        for png_file in png_files:
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            tab_layout.setContentsMargins(8, 8, 8, 8)

            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)

            pixmap = QPixmap(str(png_file))
            if not pixmap.isNull():
                lbl = QLabel()
                lbl.setPixmap(pixmap.scaledToWidth(900, Qt.TransformationMode.SmoothTransformation))
                lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                scroll.setWidget(lbl)
                tab_layout.addWidget(scroll)

                info = QLabel(f"{png_file.name}  ({png_file.stat().st_size / 1024:.0f} KB)")
                info.setStyleSheet("color: #60646c; font-size: 11px;")
                tab_layout.addWidget(info)
            else:
                lbl = QLabel(f"Could not load {png_file.name}")
                lbl.setStyleSheet("color: #e76f51; padding: 20px;")
                tab_layout.addWidget(lbl)

            name = png_file.stem[:20]
            self.file_tabs.addTab(tab, name)

        # Then CSV tables
        for csv_file in csv_files:
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            tab_layout.setContentsMargins(8, 8, 8, 8)

            try:
                import pandas as pd
                df = pd.read_csv(csv_file)
                table = QTableWidget()
                table.setRowCount(min(len(df), 500))
                table.setColumnCount(len(df.columns))
                table.setHorizontalHeaderLabels(df.columns)
                table.setAlternatingRowColors(True)
                table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

                for i in range(min(len(df), 500)):
                    for j, col in enumerate(df.columns):
                        val = str(df.iloc[i, j]) if pd.notna(df.iloc[i, j]) else ""
                        item = QTableWidgetItem(val)
                        table.setItem(i, j, item)

                table.horizontalHeader().setStretchLastSection(True)
                tab_layout.addWidget(table)

                info = QLabel(f"{len(df)} rows  ·  {csv_file.name}")
                info.setStyleSheet("color: #60646c; font-size: 11px;")
                tab_layout.addWidget(info)

            except Exception as e:
                lbl = QLabel(f"Could not load {csv_file.name}: {e}")
                lbl.setStyleSheet("color: #e76f51; padding: 20px;")
                tab_layout.addWidget(lbl)

            name = csv_file.stem[:20]
            self.file_tabs.addTab(tab, name)

        self._loaded = True

    def _open_folder(self) -> None:
        out_dir = Path(get_config_value("OUT_DIR"))
        if out_dir.exists():
            import subprocess
            subprocess.Popen(["explorer", str(out_dir)])
