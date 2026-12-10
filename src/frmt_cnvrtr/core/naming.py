"""Choosing output file names that never overwrite anything."""

from __future__ import annotations

import re
from pathlib import Path

_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def safe_stem(stem: str) -> str:
    """Make a file name part valid on Windows (keeps unicode and spaces)."""
    cleaned = _INVALID.sub("_", stem).rstrip(" .")
    if not cleaned:
        cleaned = "converted"
    if cleaned.upper() in _RESERVED:
        cleaned = f"_{cleaned}"
    return cleaned


def unique_path(path: Path, taken: set[Path] | None = None) -> Path:
    """Return `path`, or 'name (1).ext', 'name (2).ext'... if it already exists."""
    taken = taken or set()

    def free(p: Path) -> bool:
        return not p.exists() and p not in taken

    if free(path):
        return path
    i = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if free(candidate):
            return candidate
        i += 1


def parse_page_range(text: str, page_count: int) -> list[int]:
    """Parse '1-3, 5, 8-' into zero-based page indexes. Empty means all pages."""
    text = (text or "").strip()
    if not text:
        return list(range(page_count))
    pages: list[int] = []
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d*)\s*-\s*(\d*)", part)
        if m:
            start = int(m.group(1)) if m.group(1) else 1
            end = int(m.group(2)) if m.group(2) else page_count
        elif part.isdigit():
            start = end = int(part)
        else:
            raise ValueError(f'"{part}" is not a page number or range like 2-5.')
        if start < 1 or end < start:
            raise ValueError(f'"{part}" is not a valid page range.')
        for p in range(start, min(end, page_count) + 1):
            if p - 1 not in pages:
                pages.append(p - 1)
    if not pages:
        raise ValueError(f"None of those pages exist; this file has {page_count} page(s).")
    return pages
