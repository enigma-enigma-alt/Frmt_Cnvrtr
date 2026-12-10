"""The batch list: one row per file with its status and a progress bar."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QModelIndex, QRect, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionProgressBar,
    QTreeWidget,
    QTreeWidgetItem,
)

COL_FILE, COL_STATUS, COL_PROGRESS = 0, 1, 2
PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 1
OUTPUTS_ROLE = Qt.ItemDataRole.UserRole + 2

STATE_STYLE = {
    "waiting": ("Waiting", None),
    "running": ("Converting…", None),
    "ok": ("✓ Done", "#2e9d58"),
    "warning": ("⚠ Done – see notes", "#c77c0e"),
    "failed": ("✗ Failed", "#d64545"),
    "cancelled": ("Cancelled", "#8a8f98"),
}


class _ProgressDelegate(QStyledItemDelegate):
    """Draws a progress bar inside the cell (scales to thousands of rows)."""

    def paint(self, painter, option, index: QModelIndex) -> None:
        value = index.data(PROGRESS_ROLE)
        if value is None or value < 0:
            super().paint(painter, option, index)
            return
        bar = QStyleOptionProgressBar()
        bar.rect = QRect(option.rect.adjusted(4, 5, -4, -5))
        bar.minimum, bar.maximum = 0, 100
        bar.progress = int(value * 100)
        bar.textVisible = False
        bar.state = QStyle.StateFlag.State_Enabled
        QApplication.style().drawControl(QStyle.ControlElement.CE_ProgressBar, bar, painter)


class FileQueue(QTreeWidget):
    remove_requested = Signal(list)  # list[int] of row indexes

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setColumnCount(3)
        self.setHeaderLabels(["File", "Status", "Progress"])
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setItemDelegateForColumn(COL_PROGRESS, _ProgressDelegate(self))
        header = self.header()
        header.setSectionResizeMode(COL_FILE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_STATUS, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_PROGRESS, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(COL_PROGRESS, 120)
        header.setStretchLastSection(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        self.itemDoubleClicked.connect(lambda item, _col: self._reveal(item))
        self.setAccessibleName("Files to convert")
        self.locked = False

        remove = QAction("Remove from list", self)
        remove.setShortcut(QKeySequence.StandardKey.Delete)
        remove.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        remove.triggered.connect(self._remove_selected)
        self.addAction(remove)
        self._remove_action = remove

    # -- content ----------------------------------------------------------------
    def set_files(self, files: list[Path]) -> None:
        self.clear()
        for path in files:
            item = QTreeWidgetItem([path.name, "", ""])
            item.setToolTip(COL_FILE, str(path))
            self.addTopLevelItem(item)
            self.set_state(self.topLevelItemCount() - 1, "waiting")

    def set_state(self, row: int, state: str, tooltip: str = "", outputs=None) -> None:
        item = self.topLevelItem(row)
        if item is None:
            return
        text, color = STATE_STYLE[state]
        item.setText(COL_STATUS, text)
        item.setToolTip(COL_STATUS, tooltip)
        item.setForeground(COL_STATUS, QBrush(QColor(color)) if color else QBrush())
        if state == "waiting":
            item.setData(COL_PROGRESS, PROGRESS_ROLE, -1)
        elif state in ("ok", "warning"):
            item.setData(COL_PROGRESS, PROGRESS_ROLE, 1.0)
        elif state in ("failed", "cancelled"):
            item.setData(COL_PROGRESS, PROGRESS_ROLE, -1)
        if outputs is not None:
            item.setData(COL_FILE, OUTPUTS_ROLE, [str(p) for p in outputs])
            if outputs:
                item.setToolTip(COL_FILE, "Saved as:\n" + "\n".join(str(p) for p in outputs[:10]))

    def set_progress(self, row: int, fraction: float) -> None:
        item = self.topLevelItem(row)
        if item is not None:
            item.setData(COL_PROGRESS, PROGRESS_ROLE, fraction)

    def state_text(self, row: int) -> str:
        item = self.topLevelItem(row)
        return item.text(COL_STATUS) if item else ""

    # -- actions ----------------------------------------------------------------
    def _selected_rows(self) -> list[int]:
        return sorted(self.indexOfTopLevelItem(i) for i in self.selectedItems())

    def _remove_selected(self) -> None:
        rows = self._selected_rows()
        if rows and not self.locked:
            self.remove_requested.emit(rows)

    def _menu(self, pos) -> None:
        item = self.itemAt(pos)
        menu = QMenu(self)
        if item is not None and item.data(COL_FILE, OUTPUTS_ROLE):
            menu.addAction("Show converted file", lambda: self._reveal(item))
        if not self.locked and self.selectedItems():
            menu.addAction(self._remove_action)
        if not menu.isEmpty():
            menu.exec(self.viewport().mapToGlobal(pos))

    @staticmethod
    def _reveal(item: QTreeWidgetItem) -> None:
        outputs = item.data(COL_FILE, OUTPUTS_ROLE) or []
        if outputs and sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", str(Path(outputs[0]))])  # noqa: S603,S607
