"""Creates tiny, license-free sample files for tests.

Samples are generated on the fly (rather than stored as binary files) so the repo
stays small and every sample is obviously our own work.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def make_image(path: Path, size=(64, 48), mode="RGB", alpha=False) -> Path:
    im = Image.new("RGBA" if alpha else mode, size, (30, 120, 200, 255) if alpha or mode == "RGB" else 128)
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, 30, 30), fill=(250, 200, 40, 255) if im.mode in ("RGB", "RGBA") else 255)
    if alpha:
        d.rectangle((40, 0, 63, 47), fill=(0, 0, 0, 0))  # fully transparent strip
    fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
           ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF"}[path.suffix.lower()]
    if fmt in ("JPEG", "BMP") and im.mode == "RGBA":
        im = im.convert("RGB")
    im.save(path, fmt)
    return path


def make_multipage_tiff(path: Path, pages=3) -> Path:
    frames = [Image.new("RGB", (40, 30), (i * 80, 50, 100)) for i in range(pages)]
    frames[0].save(path, "TIFF", save_all=True, append_images=frames[1:])
    return path


def make_pdf(path: Path, pages=2, text="Hello PDF") -> Path:
    """A real text PDF, written with Qt (independent of the code under test)."""
    from PySide6.QtCore import QMarginsF, QRectF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A6),
                                     QPageLayout.Orientation.Portrait, QMarginsF(10, 10, 10, 10)))
    writer.setResolution(72)
    painter = QPainter(writer)
    for i in range(pages):
        if i:
            writer.newPage()
        painter.drawText(QRectF(10, 10, 200, 40), f"{text} - page {i + 1}")
        painter.fillRect(QRectF(10, 60, 80, 40), 0x3366CC)
    painter.end()
    return path
