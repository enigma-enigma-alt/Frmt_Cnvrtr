"""'More options' panel, built from the options the chosen conversion offers.

Only options that matter for the current conversion are shown, and every one
has a sensible default, so most people never need to open this panel.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from frmt_cnvrtr.core.registry import Option


class OptionsPanel(QWidget):
    toggled = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._options: list[Option] = []
        self._widgets: dict[str, QWidget] = {}

        self.toggle = QToolButton()
        self.toggle.setText("More options")
        self.toggle.setCheckable(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle.setAutoRaise(True)
        self.toggle.toggled.connect(self._on_toggle)

        self.reset_btn = QPushButton("Reset to defaults")
        self.reset_btn.setFlat(True)
        self.reset_btn.clicked.connect(self.reset)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.addWidget(self.toggle)
        head.addStretch(1)
        head.addWidget(self.reset_btn)

        self.body = QWidget()
        self.form = QFormLayout(self.body)
        self.form.setContentsMargins(24, 0, 0, 0)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(head)
        layout.addWidget(self.body)
        self._on_toggle(False)

    def _on_toggle(self, on: bool) -> None:
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)
        self.body.setVisible(on)
        self.reset_btn.setVisible(on)
        self.toggled.emit(on)

    def set_expanded(self, on: bool) -> None:
        self.toggle.setChecked(on)

    def set_options(self, options: list[Option], saved: dict[str, Any] | None = None) -> None:
        saved = saved or {}
        while self.form.rowCount():
            self.form.removeRow(0)
        self._widgets.clear()
        self._options = options
        for opt in options:
            widget = self._make_widget(opt)
            self._set_value(opt, widget, opt.coerce(saved.get(opt.key, opt.default)))
            label = QLabel(opt.label + ":") if opt.kind != "bool" else QLabel("")
            if opt.help:
                widget.setToolTip(opt.help)
                label.setToolTip(opt.help)
            self.form.addRow(label, widget)
            self._widgets[opt.key] = widget
        self.setVisible(bool(options))

    @staticmethod
    def _make_widget(opt: Option) -> QWidget:
        if opt.kind == "int":
            w = QSpinBox()
            w.setRange(opt.minimum if opt.minimum is not None else -(2**31),
                       opt.maximum if opt.maximum is not None else 2**31 - 1)
            w.setSuffix(opt.suffix)
            w.setAccelerated(True)
            if opt.key == "max_side":
                w.setSpecialValueText("no limit")
            return w
        if opt.kind == "choice":
            w = QComboBox()
            for value, label in opt.choices:
                w.addItem(label, value)
            return w
        if opt.kind == "bool":
            return QCheckBox(opt.label)
        w = QLineEdit()
        w.setPlaceholderText(opt.help or "")
        w.setMinimumWidth(320)
        return w

    @staticmethod
    def _set_value(opt: Option, w: QWidget, value: Any) -> None:
        if isinstance(w, QSpinBox):
            w.setValue(int(value))
        elif isinstance(w, QComboBox):
            idx = w.findData(value)
            w.setCurrentIndex(idx if idx >= 0 else 0)
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(value))
        elif isinstance(w, QLineEdit):
            w.setText(str(value or ""))

    def values(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for opt in self._options:
            w = self._widgets[opt.key]
            if isinstance(w, QSpinBox):
                out[opt.key] = w.value()
            elif isinstance(w, QComboBox):
                out[opt.key] = w.currentData()
            elif isinstance(w, QCheckBox):
                out[opt.key] = w.isChecked()
            elif isinstance(w, QLineEdit):
                out[opt.key] = w.text().strip()
        return out

    def reset(self) -> None:
        for opt in self._options:
            self._set_value(opt, self._widgets[opt.key], opt.default)

    def widget(self, key: str) -> QWidget | None:
        return self._widgets.get(key)
