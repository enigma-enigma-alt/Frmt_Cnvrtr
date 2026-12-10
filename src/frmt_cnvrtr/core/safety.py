"""Limits that protect against malicious or absurdly large input files."""

from __future__ import annotations

import zipfile
from pathlib import Path

from frmt_cnvrtr.core.registry import ConversionError

# Largest image we will decode (pixels). 250 MP ≈ 1 GB of memory as RGBA.
MAX_IMAGE_PIXELS = 250_000_000
# Largest rendered page (pixels) when turning PDF pages into images.
MAX_RENDER_PIXELS = 120_000_000
# Office files are zip archives; refuse ones that unpack to more than this.
MAX_UNZIPPED_BYTES = 2_000_000_000
MAX_ZIP_RATIO = 200
MAX_ZIP_ENTRIES = 20_000


def configure_pillow() -> None:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def check_zip_container(path: Path) -> None:
    """Guard against 'zip bombs' hidden in DOCX/XLSX/PPTX files."""
    try:
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
    except zipfile.BadZipFile as exc:
        raise ConversionError("This file is damaged or is not really an Office file.") from exc
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ConversionError("This file contains an unusually large number of parts and was not opened.")
    total = sum(i.file_size for i in infos)
    packed = max(1, sum(i.compress_size for i in infos))
    if total > MAX_UNZIPPED_BYTES or total / packed > MAX_ZIP_RATIO and total > 50_000_000:
        raise ConversionError(
            "This file would expand to an unsafe size when opened, so it was not converted."
        )
