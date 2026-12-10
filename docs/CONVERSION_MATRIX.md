# Conversion matrix

What Frmt Cnvrtr can convert, how good the result is, and what to expect.
The app only offers the targets listed here for each kind of input file.

**Quality levels**
- **High** — the result should look the same as the original.
- **Good** — content and structure (headings, lists, tables, images) are kept; styling may differ.
- **Medium** — content is kept; page layout and fonts are approximate.
- **Basic** — the main content is kept, but the result will look different. The app shows a warning.

**Status**: ✅ available · 🛠 planned for version 1 (not built yet)

| From | To | Quality | Engine | Known limits | Status |
|---|---|---|---|---|---|
| PNG, JPEG, WEBP, BMP, TIFF | each other | High | Pillow | Transparency becomes white in JPEG/BMP. Animated images: first frame only. Multi-page TIFF → PDF/TIFF keeps every page. | ✅ |
| PNG, JPEG, WEBP, BMP, TIFF | PDF | High | Pillow | Large photos get a page about A4 size; the pixels are not reduced. | ✅ |
| PDF | PNG, JPEG, WEBP, BMP, TIFF | High | pypdfium2 | One image per page (TIFF: one multi-page file). Resolution (DPI) and page range adjustable. Very large pages are rendered at lower DPI, with a warning. | ✅ |
| PDF | TXT, MD, HTML | Good | pdfplumber | Scanned PDFs (pictures of pages) have no text: warning, no OCR. | 🛠 |
| PDF | DOCX | Basic | pdfplumber + python-docx | Text, simple tables and images come across; layout is not kept. | 🛠 |
| PDF | PPTX | Basic | pypdfium2 + python-pptx | Each page becomes a picture on a slide (not editable text). | 🛠 |
| DOCX | MD, HTML, TXT | Good | mammoth | Headers, footers, comments and tracked changes are dropped. | 🛠 |
| DOCX | PDF | Medium | mammoth + Qt | Page layout and fonts are approximate. | 🛠 |
| MD, TXT, HTML | each other, DOCX, PDF | Good–High | markdown-it-py, markdownify, python-docx, Qt | HTML: scripts ignored, simple styling only. | 🛠 |
| XLSX | CSV | High | openpyxl | Values only (not formulas); one CSV per sheet. | 🛠 |
| CSV | XLSX | High | openpyxl | Everything is stored as text or numbers; no formatting. | 🛠 |
| XLSX, CSV | PDF, HTML, MD | Medium | openpyxl + Qt | Charts and images are not included; wide sheets are split. | 🛠 |
| PPTX | TXT, MD | Good | python-pptx | Slide text and speaker notes; no pictures. | 🛠 |
| PPTX | PDF | Basic | python-pptx + Qt | One page per slide with text, tables and pictures — does not look like the slides. | 🛠 |

## Not supported in version 1

- PowerPoint → images, Word ↔ PowerPoint, anything → Excel except CSV.
- Reading text from scanned documents (OCR).
- Password-protected files (the app says so clearly).
- Audio and video.

## Options

| Conversion | Option | Default |
|---|---|---|
| → JPEG, WEBP | Quality | 90 % |
| → WEBP | Lossless | off |
| Image → image / PDF | Resize, longest side | 100 %, no limit |
| PDF → image | Resolution, pages | 150 DPI, all pages |

## Safety limits

- Images over 250 megapixels are refused (protects against "decompression bomb" files).
- Rendered PDF pages are capped at 120 megapixels.
- Every conversion runs in a separate background process with a time limit
  (2 minutes plus 1 minute per 10 MB, at most 1 hour).
