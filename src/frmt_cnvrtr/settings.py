"""User settings, stored as a small JSON file in %APPDATA%\\Frmt Cnvrtr.

Settings are loaded leniently: a missing, damaged or partly invalid file never
stops the app from starting; bad values simply fall back to defaults.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from frmt_cnvrtr import APP_NAME

THEMES = ("system", "light", "dark")
OUTPUT_MODES = ("beside_source", "folder")


def config_dir() -> Path:
    """Folder that holds settings.json. Overridable for tests."""
    override = os.environ.get("FRMT_CNVRTR_CONFIG_DIR")
    if override:
        return Path(override)
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(base) / APP_NAME


@dataclass
class Settings:
    theme: str = "system"
    output_mode: str = "beside_source"
    last_output_dir: str = ""
    last_input_dir: str = ""
    check_updates: bool = True
    window_geometry: str = ""  # base64 of QMainWindow.saveGeometry()
    extra: dict = field(default_factory=dict)  # forward-compatible bucket

    def validate(self) -> None:
        if self.theme not in THEMES:
            self.theme = "system"
        if self.output_mode not in OUTPUT_MODES:
            self.output_mode = "beside_source"
        if not isinstance(self.check_updates, bool):
            self.check_updates = True
        for name in ("last_output_dir", "last_input_dir", "window_geometry"):
            if not isinstance(getattr(self, name), str):
                setattr(self, name, "")
        if not isinstance(self.extra, dict):
            self.extra = {}


def settings_path() -> Path:
    return config_dir() / "settings.json"


def load_settings() -> Settings:
    path = settings_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    known = {f.name for f in fields(Settings)}
    s = Settings(**{k: v for k, v in raw.items() if k in known})
    s.validate()
    return s


def save_settings(s: Settings) -> None:
    """Write atomically so a crash mid-write can't corrupt the file."""
    s.validate()
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(asdict(s), fh, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
