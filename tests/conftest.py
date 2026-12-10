import os
import sys

import pytest

# Tests never show windows. On Windows we keep Qt's normal platform because its
# "offscreen" mode can't find Windows fonts (PDF text would come out garbled).
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Never touch the real user's settings during tests."""
    monkeypatch.setenv("FRMT_CNVRTR_CONFIG_DIR", str(tmp_path / "config"))
    yield tmp_path / "config"


@pytest.fixture(autouse=True)
def fail_on_qt_slot_errors(monkeypatch):
    """Qt only prints exceptions raised inside signal handlers; make them fail the test."""
    import sys

    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda *exc: errors.append(exc))
    yield
    if errors:
        _, value, tb = errors[0]
        raise value.with_traceback(tb)


@pytest.fixture(scope="session", autouse=True)
def qapp():
    """One full QApplication for the whole test run, created before anything else
    (some converters create a lighter Qt object, which can't host windows)."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
