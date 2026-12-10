"""About box: version, license summary, and the full license / third-party notices."""

from __future__ import annotations

import platform
from pathlib import Path

from PySide6 import __version__ as pyside_version
from PySide6.QtCore import Qt, QUrl, qVersion
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from frmt_cnvrtr import APP_NAME, REPO_NAME, REPO_OWNER, __version__, paths
from frmt_cnvrtr.ui.icons import app_icon

REPO_URL = f"https://github.com/{REPO_OWNER}/{REPO_NAME}"

LICENSE_SUMMARY = (
    "Free to use, at home or at work. You may not change, copy, share or sell the app or its "
    "source code. The source code is public only so anyone can check what the app does."
)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return f"(Couldn't find {path.name}. It should be in {path.parent}.)"


class TextDialog(QDialog):
    """Shows a long text (plain or Markdown) in a scrollable, selectable view."""

    def __init__(self, title: str, text: str, markdown: bool, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 560)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        if markdown:
            self.view.setMarkdown(text)
        else:
            self.view.setPlainText(text)
            self.view.setLineWrapMode(QTextBrowser.LineWrapMode.WidgetWidth)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.view)
        layout.addWidget(buttons)


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME}")
        self.setMinimumWidth(500)

        icon = QLabel()
        icon.setPixmap(app_icon().pixmap(72, 72))
        icon.setAlignment(Qt.AlignmentFlag.AlignTop)

        title = QLabel(f"<span style='font-size:16pt; font-weight:600'>{APP_NAME}</span><br>"
                       f"Version {__version__}")
        title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body = QLabel(
            "Converts documents, images, spreadsheets and slides between formats — entirely on "
            "this PC. Your files are never uploaded. The only internet use is the optional check "
            "for new versions.<br><br>"
            "© 2026 Enigma. All rights reserved.<br>"
            f"<i>{LICENSE_SUMMARY}</i><br><br>"
            f"<a href='{REPO_URL}'>{REPO_URL}</a>"
        )
        body.setWordWrap(True)
        body.setOpenExternalLinks(True)
        # (No Windows name: Windows 11 still reports itself as "10" to programs.)
        tech = QLabel(f"Python {platform.python_version()} · Qt {qVersion()} · PySide6 {pyside_version}")
        tech.setObjectName("Muted")
        tech.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        top = QHBoxLayout()
        top.addWidget(icon)
        text = QVBoxLayout()
        text.addWidget(title)
        text.addWidget(body)
        text.addWidget(tech)
        top.addLayout(text, 1)

        self.license_btn = QPushButton("License")
        self.license_btn.clicked.connect(self.show_license)
        self.notices_btn = QPushButton("Third-party notices")
        self.notices_btn.clicked.connect(self.show_notices)
        self.folder_btn = QPushButton("License files…")
        self.folder_btn.setToolTip("Open the folder with the full license text of every included library")
        self.folder_btn.clicked.connect(self.open_licenses_folder)
        self.folder_btn.setVisible(paths.licenses_dir().is_dir())
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addWidget(self.license_btn)
        buttons.addWidget(self.notices_btn)
        buttons.addWidget(self.folder_btn)
        buttons.addStretch(1)
        buttons.addWidget(close)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addSpacing(8)
        layout.addLayout(buttons)

    def license_dialog(self) -> TextDialog:
        return TextDialog(f"{APP_NAME} license", _read(paths.license_file()), markdown=False, parent=self)

    def notices_dialog(self) -> TextDialog:
        return TextDialog("Third-party notices", _read(paths.notices_file()), markdown=True, parent=self)

    def show_license(self) -> None:
        self.license_dialog().exec()

    def show_notices(self) -> None:
        self.notices_dialog().exec()

    def open_licenses_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.licenses_dir())))
