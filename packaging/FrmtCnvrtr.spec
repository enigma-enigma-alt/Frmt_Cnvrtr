# PyInstaller recipe for Frmt Cnvrtr. Run through build.ps1, not directly.
# "One folder" mode: the exe sits next to its libraries, which starts faster than a
# single self-extracting exe and keeps the Qt (LGPL) libraries as replaceable files.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent  # noqa: F821 - provided by PyInstaller
SRC = ROOT / "src"
ASSETS = SRC / "frmt_cnvrtr" / "assets"
BUILD = ROOT / "build"
sys.path.insert(0, str(SRC))  # so collect_submodules can find our own package

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(SRC)],
    datas=[(str(ASSETS), "frmt_cnvrtr/assets")],
    hiddenimports=collect_submodules("frmt_cnvrtr") + ["PySide6.QtSvg", "PySide6.QtNetwork"],
    excludes=["tkinter", "pytest", "ruff", "PyInstaller", "setuptools", "pip"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FrmtCnvrtr",
    icon=str(ASSETS / "icon.ico"),
    version=str(BUILD / "version_info.txt"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="FrmtCnvrtr", upx=False)  # noqa: F821
