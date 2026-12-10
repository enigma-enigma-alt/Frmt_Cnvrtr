"""Access to bundled icons (works both from source and inside the packaged app)."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from PySide6.QtGui import QIcon

ASSETS = Path(__file__).resolve().parent.parent / "assets"


@cache
def app_icon() -> QIcon:
    ico = ASSETS / "icon.ico"
    return QIcon(str(ico if ico.exists() else ASSETS / "icon.svg"))
