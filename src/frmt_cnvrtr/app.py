"""Application entry point."""

from __future__ import annotations

import json
import multiprocessing
import sys
from pathlib import Path

from frmt_cnvrtr import APP_ID, APP_NAME, __version__

SELFTEST_FLAG = "--selftest-convert"
SELFTEST_UPDATE_FLAG = "--selftest-update"


def _set_windows_app_id() -> None:
    """Make Windows group the taskbar button under our own icon."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except (AttributeError, OSError):
            pass


def _selftest(args: list[str]) -> int:
    """Hidden diagnostic used by the build script to prove the packaged app converts files:
    FrmtCnvrtr.exe --selftest-convert SOURCE FORMAT OUTPUT_FOLDER RESULT.json"""
    from frmt_cnvrtr.core.runner import run_job

    try:
        source, fmt, out_dir, result_file = args[:4]
    except ValueError:
        return 2
    import faulthandler

    # If the conversion hangs, write where it is stuck next to the result file.
    trace = open(result_file + ".trace.txt", "w", encoding="utf-8")  # noqa: SIM115
    faulthandler.dump_traceback_later(120, exit=True, file=trace)
    try:
        result = run_job(Path(source), fmt, Path(out_dir), timeout=110)
        data = {"status": result.status, "outputs": [str(p) for p in result.outputs],
                "warnings": result.warnings, "error": result.error, "details": result.details}
    except BaseException as exc:  # noqa: BLE001 - report instead of showing a crash dialog
        import traceback

        data = {"status": "crashed", "outputs": [], "warnings": [], "error": repr(exc),
                "details": traceback.format_exc()}
    faulthandler.cancel_dump_traceback_later()
    Path(result_file).write_text(json.dumps(data), encoding="utf-8")
    return 0 if data["status"] == "ok" else 1


def _selftest_update(args: list[str]) -> int:
    """Hidden diagnostic: FrmtCnvrtr.exe --selftest-update RESULT.json (checks HTTPS works)."""
    from dataclasses import asdict

    from frmt_cnvrtr.core import updater

    if not args:
        return 2
    result = updater.check()
    Path(args[0]).write_text(json.dumps(asdict(result)), encoding="utf-8")
    return 0 if result.status != "error" else 1


def main(argv: list[str] | None = None) -> int:
    multiprocessing.freeze_support()  # needed for background workers in the packaged exe
    argv = list(sys.argv if argv is None else argv)
    if SELFTEST_FLAG in argv:
        return _selftest(argv[argv.index(SELFTEST_FLAG) + 1:])
    if SELFTEST_UPDATE_FLAG in argv:
        return _selftest_update(argv[argv.index(SELFTEST_UPDATE_FLAG) + 1:])
    _set_windows_app_id()

    from PySide6.QtWidgets import QApplication

    from frmt_cnvrtr.settings import load_settings
    from frmt_cnvrtr.ui import theme
    from frmt_cnvrtr.ui.icons import app_icon
    from frmt_cnvrtr.ui.single_instance import SingleInstance, send_to_primary

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName(APP_NAME)
    app.setWindowIcon(app_icon())

    # Files passed on the command line (e.g. from the Explorer right-click menu).
    files = [str(Path(a).resolve()) for a in argv[1:] if not a.startswith("-")]
    instance = SingleInstance()
    if instance.is_secondary and send_to_primary(files):
        return 0  # an open window took the files
    instance.listen()
    app.aboutToQuit.connect(instance.close)

    settings = load_settings()
    theme.apply_theme(app, settings.theme)

    from frmt_cnvrtr.ui.main_window import MainWindow

    window = MainWindow(settings)
    instance.files_received.connect(window.receive_files)
    if files:
        window.add_files([Path(f) for f in files])
    window.show()
    from PySide6.QtCore import QTimer

    QTimer.singleShot(2500, window.check_for_updates_automatically)  # after the window is up
    return app.exec()
