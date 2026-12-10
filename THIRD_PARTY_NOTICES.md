# Third-party notices

Frmt Cnvrtr includes the following third-party components. Each is used under its own license,
reproduced or linked below. This file ships with the app.

| Component | Version | License | How it is used |
|---|---|---|---|
| Python runtime | 3.13 | PSF License 2.0 | Runs the app (bundled interpreter) |
| Qt for Python (PySide6-Essentials, shiboken6) | 6.12.1 | LGPL-3.0 | User interface; shipped as separate, replaceable library files |
| Pillow | 13.0.0 | MIT-CMU (HPND) | Reading and writing images |
| pypdfium2 | 5.15.2 | Apache-2.0 / BSD-3-Clause | Python access to PDFium |
| pdfplumber | 0.11.11 | MIT | Reading text and tables from PDFs |
| pdfminer.six | 20260107 | MIT | PDF parsing (used by pdfplumber) |
| cryptography (includes OpenSSL) | 51.0.1 | Apache-2.0 or BSD-3-Clause; OpenSSL: Apache-2.0 | Opening encrypted PDFs (used by pdfminer.six) |
| cffi, pycparser | 2.1.1, 3.12 | MIT-0, BSD-3-Clause | Support libraries for cryptography |
| charset-normalizer | 3.5.3 | MIT | Detecting text encodings |
| python-docx | 1.2.0 | MIT | Writing Word (.docx) files |
| lxml (includes libxml2, libxslt) | 6.2.1 | BSD-3-Clause; libxml2/libxslt: MIT | XML handling for Word files |
| typing_extensions | 4.16.0 | PSF-2.0 | Support library for python-docx |
| mammoth, cobble | 1.13.1, 0.1.4 | BSD-2-Clause | Reading Word (.docx) files |
| markdown-it-py, mdurl | 4.3.0, 0.1.2 | MIT | Reading Markdown |
| markdownify | 1.2.4 | MIT | Writing Markdown |
| Beautiful Soup 4, soupsieve | 4.15.0, 4.1.4 | MIT | Reading and cleaning HTML |
| openpyxl, et_xmlfile | 3.1.5, 2.0.0 | MIT | Reading and writing Excel (.xlsx) files |
| defusedxml | 0.7.1 | PSF-2.0 | Safe XML parsing for Excel files |
| python-pptx | 1.0.2 | MIT | Reading and writing PowerPoint (.pptx) files |
| XlsxWriter | 3.3.5 | BSD-2-Clause | Required by python-pptx |
| PDFium (inside pypdfium2) | 159.0.8149.0 | BSD-3-Clause, with bundled FreeType (FTL), libjpeg-turbo (IJG/BSD), libpng, libtiff, zlib, OpenJPEG (BSD-2), lcms2 (MIT), ICU (Unicode), HarfBuzz (MIT), Abseil (Apache-2.0) | Opening and rendering PDF pages |

Packaging tool: the app's start-up program comes from **PyInstaller 6.22.3** (GPL-2.0 with a
special exception that allows it to be used in closed-source programs). The installer is made
with **Inno Setup** (Inno Setup License); neither changes this app's license.

All license texts are included in the app folder under `licenses\`.

## GNU Lesser General Public License v3 (Qt for Python)

Qt for Python is © The Qt Company Ltd. and is licensed under the GNU LGPL v3
(https://www.gnu.org/licenses/lgpl-3.0.html). The Qt libraries are included unmodified as
separate DLL files in the app folder, and you may replace them with your own compatible
versions. Qt source code is available from https://download.qt.io/official_releases/QtForPython/.

## Pillow

Copyright © 1997-2011 by Secret Labs AB; © 1995-2011 by Fredrik Lundh and contributors;
© 2010 by Jeffrey A. Clark and contributors. Licensed under the MIT-CMU (HPND) license:
https://github.com/python-pillow/Pillow/blob/main/LICENSE

## pypdfium2 and PDFium

pypdfium2 © 2026 pypdfium2-team, licensed under Apache-2.0 or BSD-3-Clause.
PDFium © 2014 The PDFium Authors, licensed under BSD-3-Clause. The full license texts of PDFium
and every library compiled into it are shipped in the app folder under `licenses/pypdfium2/`.

## Python Software Foundation License (Python)

Copyright © 2001 Python Software Foundation. All rights reserved.
License: https://docs.python.org/3/license.html
