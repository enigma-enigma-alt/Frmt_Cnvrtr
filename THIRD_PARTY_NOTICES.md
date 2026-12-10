# Third-party notices

Frmt Cnvrtr includes the following third-party components. Each is used under its own license,
reproduced or linked below. This file ships with the app.

| Component | Version | License | How it is used |
|---|---|---|---|
| Python runtime | 3.13 | PSF License 2.0 | Runs the app (bundled interpreter) |
| Qt for Python (PySide6-Essentials, shiboken6) | 6.12.1 | LGPL-3.0 | User interface; shipped as separate, replaceable library files |
| Pillow | 13.0.0 | MIT-CMU (HPND) | Reading and writing images |
| pypdfium2 | 5.15.2 | Apache-2.0 / BSD-3-Clause | Python access to PDFium |
| PDFium (inside pypdfium2) | 159.0.8149.0 | BSD-3-Clause, with bundled FreeType (FTL), libjpeg-turbo (IJG/BSD), libpng, libtiff, zlib, OpenJPEG (BSD-2), lcms2 (MIT), ICU (Unicode), HarfBuzz (MIT), Abseil (Apache-2.0) | Opening and rendering PDF pages |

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
