"""Start-up script for the packaged app (PyInstaller turns this into FrmtCnvrtr.exe)."""

import sys

from frmt_cnvrtr.app import main

if __name__ == "__main__":
    sys.exit(main())
