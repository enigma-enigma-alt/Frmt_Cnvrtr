"""Application entry point."""

from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from frmt_cnvrtr import APP_ID, APP_NAME, __version__
from frmt_cnvrtr.settings import load_settings
from frmt_cnvrtr.ui import theme
from frmt_cnvrtr.ui.icons import app_icon


def _set_windows_app_id() -> None:
    """Make Windows group the taskbar button under our own icon."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()  # needed for background workers in the packaged exe
    argv = list(sys.argv if argv is None else argv)
    _set_windows_app_id()

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_NAME)
    app.setWindowIcon(app_icon())

    settings = load_settings()
    theme.apply_theme(app, settings.theme)

    from frmt_cnvrtr.ui.main_window import MainWindow

    window = MainWindow(settings)
    # Files passed on the command line (e.g. from the Explorer right-click menu).
    initial = [Path(a) for a in argv[1:] if not a.startswith("-")]
    if initial:
        window.add_files(initial)
    window.show()
    return app.exec()
