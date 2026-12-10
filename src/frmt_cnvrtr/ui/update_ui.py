"""Update check in the background, and the slim notice shown when a new version exists."""

from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton

from frmt_cnvrtr.core import updater


class UpdateChecker(QObject):
    """Runs updater.check() on a background thread and reports the result."""

    finished = Signal(object, bool)  # UpdateResult, manual (True when the person asked)

    def __init__(self, parent=None, check_fn=None) -> None:
        super().__init__(parent)
        self._check = check_fn or updater.check
        self.running = False

    def start(self, manual: bool) -> None:
        if self.running:
            return
        self.running = True

        def work():
            result = self._check()
            self.running = False
            self.finished.emit(result, manual)

        threading.Thread(target=work, name="update-check", daemon=True).start()


def open_release_page(url: str) -> None:
    QDesktopServices.openUrl(QUrl(updater.safe_release_url(url)))


class UpdateBanner(QFrame):
    """'Version 1.2 is available  [See what's new]  [Skip this version]  ×'"""

    skip_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("UpdateBanner")
        self.version = ""
        self.url = updater.RELEASES_URL
        self.label = QLabel()
        self.label.setWordWrap(True)
        view = QPushButton("See what's new")
        view.setObjectName("Primary")
        view.clicked.connect(lambda: open_release_page(self.url))
        skip = QPushButton("Skip this version")
        skip.clicked.connect(self._skip)
        close = QToolButton()
        close.setText("✕")
        close.setAutoRaise(True)
        close.setToolTip("Hide until next time")
        close.clicked.connect(self.hide)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.addWidget(self.label, 1)
        layout.addWidget(view)
        layout.addWidget(skip)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        self.hide()

    def show_update(self, result: updater.UpdateResult) -> None:
        self.version = result.latest
        self.url = result.url
        self.label.setText(
            f"<b>A new version ({result.latest}) is available.</b> "
            "Download it from the release page and run the installer."
        )
        self.show()

    def _skip(self) -> None:
        self.skip_requested.emit(self.version)
        self.hide()
