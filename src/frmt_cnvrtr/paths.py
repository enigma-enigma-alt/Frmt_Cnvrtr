"""Where the app's own files (license texts, notices) live, from source or when installed."""

from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    """The installed app folder, or the project folder when running from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def license_file() -> Path:
    root = app_root()
    for name in ("LICENSE.txt", "LICENSE"):
        if (root / name).is_file():
            return root / name
    return root / "LICENSE"


def notices_file() -> Path:
    return app_root() / "THIRD_PARTY_NOTICES.md"


def licenses_dir() -> Path:
    return app_root() / "licenses"
