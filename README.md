# Frmt Cnvrtr

> **License in plain words:** you may download and use Frmt Cnvrtr for free, at home or at work.
> You may **not** change it, copy it, share it or sell it. The source code is public only so
> anyone can check what the app does. Full terms: [LICENSE](LICENSE).

Frmt Cnvrtr is a Windows app that converts files from one format to another — documents,
images and spreadsheets — **entirely on your PC**. No internet connection is needed and your
files are never uploaded anywhere.

> Status: early development (version 0.1). Conversions are being added milestone by milestone.

## Features (planned for version 1)

- Drag and drop one file, many files or a whole folder; a batch list shows progress for each file.
- Optional quality and size settings (JPEG/WEBP quality, resize, PDF resolution and pages) with
  sensible defaults.
- Documents: PDF, Word (DOCX), Markdown, plain text, HTML.
- Images: PNG, JPEG, WEBP, BMP, TIFF, and images ↔ PDF.
- Spreadsheets and slides: Excel (XLSX) ↔ CSV, PowerPoint (PPTX) → PDF/text.
- Light and dark theme (follows Windows by default).
- "Convert with Frmt Cnvrtr…" in the Explorer right-click menu.
- Optional check for new versions (can be turned off).

See [docs/CONVERSION_MATRIX.md](docs/CONVERSION_MATRIX.md) for every supported conversion and
its known limits.

## Install

Download `FrmtCnvrtr-<version>-setup.exe` from the
[Releases page](https://github.com/enigma-enigma-alt/Frmt_Cnvrtr/releases) and run it.
No administrator rights and nothing else are needed. Prefer not to install? Download the
`portable.zip`, unzip it anywhere and double-click `FrmtCnvrtr.exe`.

If Windows shows "Windows protected your PC", click **More info → Run anyway** (the installer is
not code-signed yet).

After installing, right-click any supported file in Explorer and choose
**Convert with Frmt Cnvrtr…** (on Windows 11: under *Show more options*).

## For developers

See [docs/BUILDING.md](docs/BUILDING.md).

## Privacy

Frmt Cnvrtr collects no data and has no telemetry. Its only network use is the optional
update check: shortly after start-up it asks GitHub for the newest version number (nothing about
you or your files is sent). If a newer version exists, a notice offers to open the release page in
your browser — nothing is downloaded or installed automatically. Turn it off under
**Help → Check for updates automatically**.
