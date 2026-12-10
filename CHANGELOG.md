# Changelog

All notable changes to Frmt Cnvrtr are listed here.

## [Unreleased]

## [1.0.0] - 2026-12-11

First public release. Converts documents, images, spreadsheets and slides entirely on your PC.
Every supported conversion, its quality and its limits are listed in
[the conversion matrix](https://github.com/enigma-enigma-alt/Frmt_Cnvrtr/blob/main/docs/CONVERSION_MATRIX.md).

### Added
- Main window with a drag-and-drop area, "Convert to" list and output-folder choice.
- Light and dark theme that follows Windows by default, with a manual choice under View → Theme
  that is remembered.
- Settings are remembered between runs (theme, output folder, window size and position).
- Image conversions between PNG, JPEG, WEBP, BMP and TIFF, and images → PDF.
- PDF → images (one image per page, or one multi-page TIFF).
- "Convert to" shows only the formats that make sense for the added files, with a quality hint.
- Progress bar and Cancel button; a summary at the end with clear warnings and an "Open folder" button.
- Existing files are never overwritten; a " (1)" is added to the new file's name instead.
- Document conversions between PDF, Word (DOCX), Markdown, plain text and HTML (20 combinations).
- PDF → Word/HTML/Markdown/text rebuilds headings, paragraphs, lists and tables, and removes
  repeated headers, footers and page numbers.
- Scanned PDFs are recognised and explained instead of producing empty files.
- Excel (XLSX) ↔ CSV, and Excel/CSV → PDF, HTML and Markdown tables.
- PowerPoint (PPTX) → text, Markdown, HTML and PDF handouts (with speaker notes).
- PDF → PowerPoint (each page as a picture slide).
- Batch list: when several files are added, each gets a row with its status (✓ / ⚠ / ✗) and its own
  progress bar; "Convert All", remove with Delete or right-click, double-click to show the result.
- Up to 3 files are converted at the same time on multi-core PCs.
- Dropping a folder adds the supported files inside it.
- "More options" panel with only the settings that matter for the chosen conversion (quality,
  resize, resolution, pages, page size, CSV separator, speaker notes); remembered between runs,
  with "Reset to defaults".
- Clearer radio buttons and input fields in dark mode.
- Windows installer (per-user, no administrator rights needed) and a portable zip.
- "Convert with Frmt Cnvrtr…" in the Explorer right-click menu for all supported files; several
  files right-clicked together open in one window. Removed again on uninstall.
- App icon.
- One-command build (`build.ps1`) that tests the packaged app before making the installer.
- Update check: shortly after start-up the app asks GitHub for the newest version and, if there is
  one, shows a slim notice with "See what's new" (opens the release page in your browser) and
  "Skip this version". Nothing is downloaded or installed automatically. Works quietly offline,
  can be run by hand (Help → Check for updates now) and switched off (Help → Check for updates
  automatically).
- About box with version, license summary, the full license, the third-party notices, and a
  button that opens the folder with every included library's license text.
- Automatic checks on GitHub for every pull request (tests, code style, packaged-app check) and
  automatic publishing of the installer, portable zip and checksums when a version tag is pushed.
