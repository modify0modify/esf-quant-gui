"""Dashboard view — quick overview, run buttons, key metrics."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QPushButton, QGridLayout, QFrame, QCheckBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from .config_loader import get_all_config, get_config_value


class _MetricCard(QFrame):
    """A single metric display card."""

    def __init__(self, title: str, value: str, subtitle: str = "", color: str = "#e8eaed"):
        super().__init__()
        self.setObjectName("metricCard")
        self.setStyleSheet(f"""
            #metricCard {{
                background: #23262b;
                border: 1px solid #2d3036;
                border-radius: 4px;
                padding: 16px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(4)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color: #9ca0a8; font-size: 11px; font-weight: 600;")
        layout.addWidget(title_lbl)

        self.value_lbl = QLabel(value)
        self.value_lbl.setStyleSheet(f"color: {color}; font-size: 24px; font-weight: 500;")
        self.value_lbl.setFont(QFont("JetBrains Mono", 24, QFont.Weight.Medium))
        layout.addWidget(self.value_lbl)

        if subtitle:
            sub = QLabel(subtitle)
            sub.setStyleSheet("color: #60646c; font-size: 11px;")
            layout.addWidget(sub)

    def set_value(self, value: str) -> None:
        self.value_lbl.setText(value)


class DashboardView(QWidget):
    """Dashboard tab — summary, quick actions, environment check."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        header = QLabel("ESF Quant System")
        header.setStyleSheet("color: #e8eaed; font-size: 24px; font-weight: 600;")
        layout.addWidget(header)

        desc = QLabel("Portfolio construction, optimisation, and risk monitoring pipeline")
        desc.setStyleSheet("color: #9ca0a8; font-size: 13px;")
        layout.addWidget(desc)

        # Quick actions
        actions_group = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout(actions_group)

        self.run_btn = QPushButton("▶ Run Full Pipeline")
        self.run_btn.setObjectName("primary")
        self.run_btn.setMinimumHeight(40)
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.monitor_btn = QPushButton("▶ Run Daily Monitor")
        self.monitor_btn.setMinimumHeight(40)
        self.monitor_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.refresh_cb = QCheckBox("Refresh data")
        self.no_charts_cb = QCheckBox("Skip charts")

        actions_layout.addWidget(self.run_btn)
        actions_layout.addWidget(self.monitor_btn)
        actions_layout.addStretch()
        actions_layout.addWidget(self.refresh_cb)
        actions_layout.addWidget(self.no_charts_cb)
        layout.addWidget(actions_group)

        # Metric cards
        metrics_group = QGroupBox("Current Configuration")
        metrics_grid = QGridLayout(metrics_group)
        metrics_grid.setSpacing(12)

        cfg = get_all_config()
        cards = [
            _MetricCard("Capital", f"${cfg.get('CAPITAL', 0):,.0f}", "Starting portfolio value", "#70c9a8"),
            _MetricCard("Beta Target", f"{cfg.get('BETA_TARGET', 0):.2f}",
                       f"Band: {cfg.get('BETA_LO', 0)}–{cfg.get('BETA_HI', 0)}", "#2a9d8f"),
            _MetricCard("Holdings", f"{cfg.get('MIN_N', 0)}–{cfg.get('MAX_N', 0)}",
                       "Min–Max positions", "#e8eaed"),
            _MetricCard("Horizon", f"{cfg.get('HORIZON_DAYS', 0)} days",
                       f"Risk simulation window", "#9ca0a8"),
        ]
        for i, card in enumerate(cards):
            metrics_grid.addWidget(card, i // 2, i % 2)
        layout.addWidget(metrics_group)

        # Status
        self.status_label = QLabel("Ready — configure settings then run the pipeline.")
        self.status_label.setStyleSheet("color: #60646c; font-size: 11px; padding: 8px 0;")
        layout.addWidget(self.status_label)

        layout.addStretch()

    def refresh_metrics(self) -> None:
        """Reload config values and update cards."""
        pass
