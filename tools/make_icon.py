"""Builds src/frmt_cnvrtr/assets/icon.ico from icon.svg (run after changing the logo).

Usage:  .venv\\Scripts\\python tools\\make_icon.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parent.parent / "src" / "frmt_cnvrtr" / "assets"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def render(renderer: QSvgRenderer, size: int) -> Image.Image:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA")


def main() -> int:
    QGuiApplication.instance() or QGuiApplication(sys.argv)
    renderer = QSvgRenderer(str(ASSETS / "icon.svg"))
    big = render(renderer, 256)
    big.save(ASSETS / "icon.ico", sizes=[(s, s) for s in SIZES],
             append_images=[render(renderer, s) for s in SIZES if s != 256])
    big.save(ASSETS / "icon-256.png")
    print("wrote", ASSETS / "icon.ico")
    return 0


if __name__ == "__main__":
    sys.exit(main())
