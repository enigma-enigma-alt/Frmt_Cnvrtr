# Technical decisions

One line per decision, newest at the bottom.

- 2026-12-11 — **Python 3.13 + PySide6 (Qt 6)**: the widest choice of converter libraries under licenses compatible with a closed app; Qt gives a polished native-feeling window.
- 2026-12-11 — **Only `PySide6-Essentials`, not the full `PySide6`**: the full package adds a web browser engine (~200 MB) we don't need.
- 2026-12-11 — **Qt "Fusion" style with our own light/dark colours**: Windows 10's native style has no dark mode; Fusion looks the same on Windows 10 and 11.
- 2026-12-11 — **Settings in `%APPDATA%\Frmt Cnvrtr\settings.json`, written atomically**: easy to inspect or delete; a damaged file falls back to defaults instead of crashing.
- 2026-12-11 — **No PyMuPDF, pdf2docx or Pandoc**: they are AGPL/GPL and would force the app to be open-source. Use pypdfium2 (Apache/BSD) and pdfplumber (MIT) instead.
- 2026-12-11 — **No bundled LibreOffice in v1**: adds ~350 MB; Word/PowerPoint → PDF use pure libraries with "basic/medium" fidelity and a warning. Kept as a possible optional engine later.
- 2026-12-11 — **Packaging: PyInstaller "one folder" + Inno Setup**: one-folder keeps Qt (LGPL) as replaceable files and starts faster than one-file; Inno Setup supports per-user installs without admin rights.
- 2026-12-11 — **Dependencies downloaded at build time, not stored in git**: no Git LFS needed.
