"""Configuration editor — grouped form fields for every config.py setting."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox,
    QPushButton, QFormLayout, QLineEdit, QDoubleSpinBox,
    QSpinBox, QCheckBox, QScrollArea, QFrame, QGridLayout,
    QTextEdit, QMessageBox, QTabWidget
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from .config_loader import (
    get_all_config, get_config_value, apply_config, validate_config,
    SCHEMA, CATEGORIES
)


class _DictEditor(QWidget):
    """Editor for a dict config value (key-value pairs)."""

    def __init__(self, attr: str, current: dict, key_label: str = "Key", val_label: str = "Value"):
        super().__init__()
        self.attr = attr
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._rows = []
        self._key_label = key_label
        self._val_label = val_label
        self._rebuild(current)

    def _rebuild(self, data: dict) -> None:
        layout = self.layout()
        # Clear existing rows
        while self._rows:
            w = self._rows.pop()
            w.deleteLater()

        if not data:
            lbl = QLabel("(empty)")
            lbl.setStyleSheet("color: #60646c; font-style: italic;")
            layout.addWidget(lbl)
            self._rows.append(lbl)
            return

        for k, v in data.items():
            row = QHBoxLayout()
            kf = QLineEdit(str(k))
            kf.setReadOnly(True)
            kf.setFixedWidth(120)
            vf = QLineEdit(str(v))
            row.addWidget(kf)
            row.addWidget(vf)
            layout.addLayout(row)
            self._rows.append((kf, vf))

    def get_value(self) -> dict:
        result = {}
        for item in self._rows:
            if isinstance(item, tuple):
                kf, vf = item
                key = kf.text().strip()
                val = vf.text().strip()
                if key:
                    try:
                        result[key] = float(val) if "." in val else int(val)
                    except ValueError:
                        result[key] = val
        return result


class _SetEditor(QWidget):
    """Editor for a set config value (tag-style input)."""

    def __init__(self, attr: str, current: set):
        super().__init__()
        self.attr = attr
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Type a value and press Enter to add...")
        layout.addWidget(self.input)

        self.tags_layout = QVBoxLayout()
        layout.addLayout(self.tags_layout)
        self._rebuild(current)

        self.input.returnPressed.connect(self._add_tag)

    def _rebuild(self, data: set) -> None:
        while self.tags_layout.count():
            item = self.tags_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for item in sorted(data):
            row = QHBoxLayout()
            lbl = QLabel(str(item))
            lbl.setStyleSheet("color: #2a9d8f;")
            btn = QPushButton("×")
            btn.setFixedSize(20, 20)
            btn.setStyleSheet("background: #e76f51; color: #fff; border: none; border-radius: 2px;")
            btn.clicked.connect(lambda checked, v=item: self._remove(v))
            row.addWidget(lbl)
            row.addWidget(btn)
            row.addStretch()
            self.tags_layout.addLayout(row)

    def _add_tag(self) -> None:
        val = self.input.text().strip()
        if val:
            self.input.clear()
            data = self._get_current_set()
            data.add(val)
            self._rebuild(data)

    def _remove(self, val) -> None:
        data = self._get_current_set()
        data.discard(val)
        self._rebuild(data)

    def _get_current_set(self) -> set:
        # Reconstruct from current labels
        s = set()
        for i in range(self.tags_layout.count()):
            item = self.tags_layout.itemAt(i)
            if item and item.layout():
                lbl = item.layout().itemAt(0)
                if lbl and lbl.widget():
                    s.add(lbl.widget().text())
        return s

    def get_value(self) -> set:
        return self._get_current_set()


class _ListEditor(QWidget):
    """Editor for a list config value."""

    def __init__(self, attr: str, current: list):
        super().__init__()
        self.attr = attr
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.text = QTextEdit()
        self.text.setPlainText("\n".join(str(x) for x in current))
        self.text.setMaximumHeight(100)
        layout.addWidget(self.text)

    def get_value(self) -> list:
        text = self.text.toPlainText().strip()
        if not text:
            return []
        result = []
        for line in text.split("\n"):
            line = line.strip()
            if line:
                try:
                    result.append(float(line))
                except ValueError:
                    result.append(line)
        return result


class _ConfigSection(QWidget):
    """A collapsible config section with form fields."""

    def __init__(self, category: str, title: str):
        super().__init__()
        self._fields = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox(title)
        self._form = QFormLayout(group)
        self._form.setSpacing(8)
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        cfg = get_all_config()
        for attr, (typ, cat, name, tooltip) in SCHEMA.items():
            if cat != category:
                continue
            value = cfg.get(attr)
            self._add_field(attr, typ, name, tooltip, value)

        layout.addWidget(group)

    def _add_field(self, attr: str, typ: type, name: str, tooltip: str, value):
        if typ == bool:
            cb = QCheckBox(name)
            cb.setChecked(bool(value))
            cb.setToolTip(tooltip)
            self._form.addRow("", cb)
            self._fields[attr] = cb
        elif typ == int:
            sp = QSpinBox()
            sp.setRange(0, 1000000)
            if value is not None:
                sp.setValue(int(value))
            sp.setToolTip(tooltip)
            self._form.addRow(name, sp)
            self._fields[attr] = sp
        elif typ == float:
            sp = QDoubleSpinBox()
            sp.setRange(-100, 100)
            sp.setDecimals(6)
            sp.setSingleStep(0.01)
            if value is not None:
                sp.setValue(float(value))
            sp.setToolTip(tooltip)
            self._form.addRow(name, sp)
            self._fields[attr] = sp
        elif typ == str:
            le = QLineEdit(str(value) if value is not None else "")
            le.setToolTip(tooltip)
            self._form.addRow(name, le)
            self._fields[attr] = le
        elif typ == dict:
            editor = _DictEditor(attr, value or {})
            editor.setToolTip(tooltip)
            lbl = QLabel(name)
            self._form.addRow(lbl, editor)
            self._fields[attr] = editor
        elif typ == set:
            editor = _SetEditor(attr, value or set())
            editor.setToolTip(tooltip)
            lbl = QLabel(name)
            self._form.addRow(lbl, editor)
            self._fields[attr] = editor
        elif typ == list:
            editor = _ListEditor(attr, value or [])
            editor.setToolTip(tooltip)
            lbl = QLabel(name)
            self._form.addRow(lbl, editor)
            self._fields[attr] = editor

    def get_changes(self) -> dict:
        """Collect all field values into a changes dict."""
        changes = {}
        cfg = get_all_config()
        for attr, widget in self._fields.items():
            _, typ, _, _ = SCHEMA[attr]
            try:
                if isinstance(widget, QCheckBox):
                    val = widget.isChecked()
                elif isinstance(widget, QSpinBox):
                    val = widget.value()
                elif isinstance(widget, QDoubleSpinBox):
                    val = widget.value()
                elif isinstance(widget, QLineEdit):
                    val = widget.text()
                elif isinstance(widget, _DictEditor):
                    val = widget.get_value()
                elif isinstance(widget, _SetEditor):
                    val = widget.get_value()
                elif isinstance(widget, _ListEditor):
                    val = widget.get_value()
                else:
                    continue
                if val != cfg.get(attr):
                    changes[attr] = val
            except Exception:
                pass
        return changes


class ConfigEditorView(QWidget):
    """Configuration tab — scrollable form with all settings grouped."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Header
        header = QWidget()
        header.setStyleSheet("background: #23262b; border-bottom: 1px solid #2d3036;")
        hlayout = QHBoxLayout(header)
        hlayout.setContentsMargins(24, 12, 24, 12)

        title = QLabel("Configuration")
        title.setStyleSheet("font-size: 18px; font-weight: 600; color: #e8eaed;")
        hlayout.addWidget(title)
        hlayout.addStretch()

        self.sleeve_sum_label = QLabel("")
        self.sleeve_sum_label.setStyleSheet("color: #60646c; font-size: 11px; padding: 0 16px;")
        hlayout.addWidget(self.sleeve_sum_label)

        self.save_btn = QPushButton("Apply Changes")
        self.save_btn.setObjectName("primary")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._apply)
        hlayout.addWidget(self.save_btn)

        self.reset_btn = QPushButton("Reset to Defaults")
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.clicked.connect(self._reset)
        hlayout.addWidget(self.reset_btn)

        layout.addWidget(header)

        # Scrollable sections
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll_widget = QWidget()
        scroll_widget.setObjectName("scroll_widget")
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setContentsMargins(24, 16, 24, 24)
        scroll_layout.setSpacing(12)

        self._sections = {}
        for cat_key, cat_name in CATEGORIES:
            section = _ConfigSection(cat_key, cat_name)
            self._sections[cat_key] = section
            scroll_layout.addWidget(section)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)

        self._error_label = QLabel("")
        self._error_label.setStyleSheet("color: #e76f51; padding: 4px 24px;")
        self._error_label.setVisible(False)
        layout.addWidget(self._error_label)

    def _apply(self) -> None:
        """Collect changes, validate, and apply."""
        all_changes = {}
        for section in self._sections.values():
            all_changes.update(section.get_changes())

        if not all_changes:
            self._error_label.setText("No changes detected.")
            self._error_label.setVisible(True)
            return

        errors = validate_config(all_changes)
        if errors:
            msg = "\n".join(errors)
            self._error_label.setText(msg)
            self._error_label.setVisible(True)
            QMessageBox.warning(self, "Validation Errors", msg)
            return

        apply_errors = apply_config(all_changes)
        if apply_errors:
            msg = "\n".join(apply_errors)
            self._error_label.setText(msg)
            self._error_label.setVisible(True)
            QMessageBox.critical(self, "Apply Errors", msg)
            return

        self._error_label.setVisible(False)
        QMessageBox.information(self, "Applied", f"Applied {len(all_changes)} change(s) successfully.")

    def _reset(self) -> None:
        """Reload from config module (discard unsaved edits)."""
        # Remove old sections and rebuild them
        scroll_widget = self.findChild(QWidget, "scroll_widget")
        if scroll_widget:
            scroll_layout = scroll_widget.layout()
            if scroll_layout:
                # Clear existing sections
                for section in list(self._sections.values()):
                    section.deleteLater()
                self._sections.clear()

                # Rebuild from current config
                for cat_key, cat_name in CATEGORIES:
                    section = _ConfigSection(cat_key, cat_name)
                    self._sections[cat_key] = section
                    scroll_layout.insertWidget(scroll_layout.count() - 1, section)

        self._error_label.setVisible(False)
        QMessageBox.information(self, "Reset", "Form values reloaded from config.py.")
