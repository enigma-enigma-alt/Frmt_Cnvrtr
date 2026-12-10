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
| PDF | TXT, MD, HTML | Good | pdfplumber (+ PDFium for pictures in HTML) | Headings are guessed from text size; repeated headers/footers and page numbers are removed. Multi-column pages may be read across columns. Scanned PDFs (pictures of pages) have no text: clear error, no OCR. | ✅ |
| PDF | DOCX | Basic | pdfplumber + PDFium + python-docx | Text, headings, lists, simple ruled tables and pictures come across; positions, columns and fonts do not. Always shows a warning. Scanned PDFs: each page becomes a picture. | ✅ |
| PDF | PPTX | Basic | pypdfium2 + python-pptx | Each page becomes a picture on a slide (not editable text). | 🛠 |
| DOCX | MD, HTML, TXT | Good | mammoth | Headers, footers, comments and tracked changes are dropped. Markdown/TXT: pictures are left out (with a warning); HTML keeps them embedded. | ✅ |
| DOCX | PDF | Medium | mammoth + Qt | Text, headings, lists, tables and pictures kept; page layout, fonts and colours are approximate. | ✅ |
| TXT | MD, HTML, DOCX, PDF | High | own code (+ Qt / python-docx) | Paragraphs and line breaks kept. Files not in UTF-8 are read in the PC's own Windows code page. | ✅ |
| MD | HTML, TXT, DOCX, PDF | Good–High | markdown-it-py, python-docx, Qt | Tables, lists, links, code and local pictures are kept; TXT drops formatting marks. | ✅ |
| HTML | MD, TXT, DOCX, PDF | Good | Beautiful Soup, markdownify, python-docx, Qt | Scripts and active content are removed. Online images are never downloaded; local images only from the HTML file's own folder. Simple styling only. | ✅ |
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
| PDF → document | Pages | all pages |
| → PDF (from documents) | Page size | A4 (Letter in the US) |

## Safety limits

- Images over 250 megapixels are refused (protects against "decompression bomb" files).
- Rendered PDF pages are capped at 120 megapixels.
- Text/HTML/Markdown files over 200 MB are refused; Word files that would unpack to more than
  2 GB ("zip bombs") are refused; at most 300 pictures are taken from one PDF.
- Every conversion runs in a separate background process with a time limit
  (2 minutes plus 1 minute per 10 MB, at most 1 hour).
