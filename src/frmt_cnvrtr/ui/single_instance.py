"""Keeps one Frmt Cnvrtr window per user.

When several files are right-clicked in Explorer, Windows starts the app once
per file. The first copy becomes the "primary"; every later copy hands its files
to the primary over a private local channel and exits, so all files end up in one
window's batch list.
"""

from __future__ import annotations

import getpass
import json
import re
import sys
import time

import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

CONNECT_TIMEOUT_MS = 500
STARTUP_WAIT_S = 8.0


def _ident() -> str:
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = "user"
    return re.sub(r"[^A-Za-z0-9_.-]", "_", user)[:40]


def server_name() -> str:
    return f"FrmtCnvrtr-{_ident()}"


class _Mutex:
    """A Windows named mutex: exactly one process can be the first to create it."""

    def __init__(self, name: str) -> None:
        self.handle = None
        self.already_exists = False
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
        self.handle = kernel32.CreateMutexW(None, False, name)
        error_already_exists = 183
        self.already_exists = ctypes.get_last_error() == error_already_exists


def send_to_primary(paths: list[str], name: str | None = None, wait_s: float = STARTUP_WAIT_S) -> bool:
    """Try to give `paths` to an already-running window. True if it took them."""
    name = name or server_name()
    if sys.platform == "win32":
        # Let the primary window come to the front (Windows only allows this if we grant it).
        try:
            import ctypes

            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except (AttributeError, OSError):
            pass
    deadline = time.monotonic() + wait_s
    payload = json.dumps({"files": paths}).encode("utf-8")
    while True:
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(CONNECT_TIMEOUT_MS):
            sock.write(payload)
            sock.flush()
            ok = sock.waitForBytesWritten(2000)
            sock.disconnectFromServer()
            return ok
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)  # the primary may still be starting up


class SingleInstance(QObject):
    """Owned by the primary process; emits files sent by later copies."""

    files_received = Signal(list)

    def __init__(self, name: str | None = None) -> None:
        super().__init__()
        self.name = name or server_name()
        self.mutex = _Mutex(f"Local\\{self.name}")
        self.server: QLocalServer | None = None
        self._sockets: set[QLocalSocket] = set()

    @property
    def is_secondary(self) -> bool:
        return self.mutex.already_exists

    def listen(self) -> bool:
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not self.server.listen(self.name):
            QLocalServer.removeServer(self.name)
            if not self.server.listen(self.name):
                return False
        self.server.newConnection.connect(self._on_connection)
        return True

    def _on_connection(self) -> None:
        while self.server is not None and self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            sock.setProperty("frmt_buffer", b"")
            sock.readyRead.connect(lambda sock=sock: self._read(sock))
            sock.disconnected.connect(lambda sock=sock: self._finish(sock))
            self._sockets.add(sock)

    @staticmethod
    def _read(sock: QLocalSocket) -> None:
        if shiboken6.isValid(sock):
            previous = bytes(sock.property("frmt_buffer") or b"")
            sock.setProperty("frmt_buffer", previous + bytes(sock.readAll()))

    def _finish(self, sock: QLocalSocket) -> None:
        if not shiboken6.isValid(sock) or self.server is None:
            return  # being destroyed during shutdown
        self._read(sock)
        data = bytes(sock.property("frmt_buffer") or b"")
        self._sockets.discard(sock)
        sock.deleteLater()
        try:
            files = json.loads(data.decode("utf-8")).get("files", [])
        except (ValueError, AttributeError):
            return
        if isinstance(files, list):  # an empty list just brings the window forward
            self.files_received.emit([str(f) for f in files if isinstance(f, str)])

    def close(self) -> None:
        """Stop listening; safe to call more than once (also at app exit)."""
        for sock in list(self._sockets):
            if shiboken6.isValid(sock):
                try:
                    sock.readyRead.disconnect()
                    sock.disconnected.disconnect()
                except (RuntimeError, TypeError):
                    pass
                sock.abort()
        self._sockets.clear()
        if self.server is not None and shiboken6.isValid(self.server):
            self.server.close()
        self.server = None
