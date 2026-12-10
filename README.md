# Frmt Cnvrtr

> **License in plain words:** you may download and use Frmt Cnvrtr for free, at home or at work.
> You may **not** change it, copy it, share it or sell it. The source code is public only so
> anyone can check what the app does. Full terms: [LICENSE](LICENSE) ·
> [What this does and doesn't protect](docs/LICENSING.md).

Frmt Cnvrtr is a Windows app that converts files from one format to another — documents,
images, spreadsheets and slides — **entirely on your PC**. No internet connection is needed and
your files are never uploaded anywhere.

<p align="center">
  <img src="docs/images/batch-light.png" width="48%" alt="Batch of files converted, light theme">
  <img src="docs/images/batch-dark.png" width="48%" alt="Batch of files converted, dark theme">
</p>

## What it converts

| Kind | Formats |
|---|---|
| Images | PNG, JPEG, WEBP, BMP, TIFF ↔ each other, images → PDF, PDF pages → images |
| Documents | PDF, Word (DOCX), Markdown, plain text, HTML ↔ each other |
| Spreadsheets | Excel (XLSX) ↔ CSV; Excel/CSV → PDF, HTML, Markdown |
| Slides | PowerPoint (PPTX) → PDF, HTML, text, Markdown; PDF → PowerPoint |

The app only offers conversions that make sense for the files you add, and tells you when a
result will only be approximate (for example *PDF → Word keeps the text, tables and pictures, but
not the exact page layout*). Every conversion, its quality and its limits:
[docs/CONVERSION_MATRIX.md](docs/CONVERSION_MATRIX.md).

## Features

- Drag and drop one file, many files or a whole folder; a batch list shows a status and progress
  bar for every file. Cancel at any time.
- **Right-click any supported file in Explorer → "Convert with Frmt Cnvrtr…"**
  (on Windows 11: under *Show more options*).
- Optional settings with sensible defaults: JPEG/WEBP quality, resize, PDF resolution and pages,
  page size, CSV separator, speaker notes.
- Never overwrites anything: your original is untouched and an existing result gets " (1)".
- Clear messages when something can't be converted cleanly — never a silent half-result.
- Light and dark theme (follows Windows; switch under **View → Theme**).
- Optional check for new versions (see Privacy).

## Install

Download `FrmtCnvrtr-<version>-setup.exe` from the
[Releases page](https://github.com/enigma-enigma-alt/Frmt_Cnvrtr/releases) and run it.
Windows 10 or 11 (64-bit); no administrator rights and nothing else needed. Prefer not to install?
Download the `portable.zip`, unzip it anywhere and double-click `FrmtCnvrtr.exe`.

If Windows shows "Windows protected your PC", click **More info → Run anyway** (the installer is
not code-signed yet). Uninstall from **Settings → Apps**.

## Known limitations

- No reading of text from scanned documents (OCR) yet; the app explains this when it meets one.
- PowerPoint → PDF makes a readable handout, not a picture-perfect copy of the slides.
- Word → PDF approximates page layout and fonts; PDF → Word doesn't keep exact positions or
  columns.
- Old Office formats (.doc, .xls, .ppt), password-protected files, audio and video aren't
  supported.

## Privacy

Frmt Cnvrtr collects no data and has no telemetry. Its only network use is the optional
update check: shortly after start-up it asks GitHub for the newest version number (nothing about
you or your files is sent). If a newer version exists, a notice offers to open the release page in
your browser — nothing is downloaded or installed automatically. Turn it off under
**Help → Check for updates automatically**.

## For developers and maintainers

| Guide | |
|---|---|
| [docs/BUILDING.md](docs/BUILDING.md) | Build the app and installer with one command |
| [docs/RELEASING.md](docs/RELEASING.md) | Publish a new version (automatic via a version tag) |
| [docs/BRANCH_PROTECTION.md](docs/BRANCH_PROTECTION.md) | Protect `main` on GitHub, click by click |
| [docs/MANUAL_TEST_CHECKLIST.md](docs/MANUAL_TEST_CHECKLIST.md) | What to check by hand before a release |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Why things are built the way they are |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | Included open-source components and their licenses |

Try the app from the source code:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```
