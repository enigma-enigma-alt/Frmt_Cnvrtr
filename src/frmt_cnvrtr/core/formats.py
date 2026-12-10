"""Known file formats and how to recognise them."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Format:
    id: str
    label: str
    extensions: tuple[str, ...]  # first one is used for output files
    category: str  # "image", "document", "spreadsheet", "presentation"

    @property
    def ext(self) -> str:
        return self.extensions[0]


_ALL = [
    Format("png", "PNG image", (".png",), "image"),
    Format("jpeg", "JPEG image", (".jpg", ".jpeg", ".jpe", ".jfif"), "image"),
    Format("webp", "WEBP image", (".webp",), "image"),
    Format("bmp", "BMP image", (".bmp", ".dib"), "image"),
    Format("tiff", "TIFF image", (".tif", ".tiff"), "image"),
    Format("pdf", "PDF document", (".pdf",), "document"),
    Format("docx", "Word document (DOCX)", (".docx",), "document"),
    Format("md", "Markdown", (".md", ".markdown"), "document"),
    Format("txt", "Plain text", (".txt", ".text"), "document"),
    Format("html", "Web page (HTML)", (".html", ".htm"), "document"),
    Format("xlsx", "Excel workbook (XLSX)", (".xlsx",), "spreadsheet"),
    Format("csv", "CSV table", (".csv",), "spreadsheet"),
    Format("pptx", "PowerPoint (PPTX)", (".pptx",), "presentation"),
]

FORMATS: dict[str, Format] = {f.id: f for f in _ALL}
_BY_EXT: dict[str, str] = {ext: f.id for f in _ALL for ext in f.extensions}

IMAGE_FORMATS = tuple(f.id for f in _ALL if f.category == "image")


def detect(path: Path | str) -> str | None:
    """Return the format id for a file based on its extension, or None."""
    return _BY_EXT.get(Path(path).suffix.lower())


def all_extensions() -> list[str]:
    return sorted(_BY_EXT)
