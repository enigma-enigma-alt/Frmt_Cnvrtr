"""Reads the text, tables and pictures of a PDF and rebuilds simple HTML.

A PDF stores positioned characters, not paragraphs and headings, so structure
is inferred: bigger text becomes headings, bullet-like lines become lists,
lines that follow each other closely are joined into paragraphs, and text
repeated at the top/bottom of most pages (headers, footers, page numbers) is
dropped. Uses pdfplumber (MIT) for text/tables and PDFium for pictures.
"""

from __future__ import annotations

import base64
import html
import io
import re
from collections import Counter
from dataclasses import dataclass, field

from frmt_cnvrtr.converters.doc_read import HtmlDoc
from frmt_cnvrtr.converters.pdf_images import open_pdf
from frmt_cnvrtr.core.naming import parse_page_range
from frmt_cnvrtr.core.registry import Context, ConversionError

BULLET_RE = re.compile(r"^\s*([•◦▪▫●○■□‣⁃–·*-])\s+(.*)$")
NUMBERED_RE = re.compile(r"^\s*(\d{1,3}|[a-zA-Z])[.)]\s+(.*)$")
PAGE_NUMBER_RE = re.compile(r"^\s*(page\s*)?\d+(\s*(of|/)\s*\d+)?\s*$", re.I)
MAX_IMAGES = 300
MIN_IMAGE_SIDE = 24


@dataclass
class Line:
    text: str
    top: float
    bottom: float
    x0: float
    size: float
    bold: bool


@dataclass
class Item:
    top: float
    kind: str  # "line", "table", "image"
    line: Line | None = None
    html: str = ""


@dataclass
class PdfContent:
    pages: list[list[Item]] = field(default_factory=list)
    body_size: float = 10.0
    scanned_pages: list[int] = field(default_factory=list)
    page_count: int = 0
    page_heights: list[float] = field(default_factory=list)


def _is_bold(fontname: str) -> bool:
    name = (fontname or "").lower()
    return any(k in name for k in ("bold", "black", "heavy", "semibold"))


def _inside(obj, boxes) -> bool:
    cx = (obj["x0"] + obj["x1"]) / 2
    cy = (obj["top"] + obj["bottom"]) / 2
    return any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes)


def _table_html(rows) -> str:
    if not rows:
        return ""
    out = ["<table>"]
    for r, row in enumerate(rows):
        tag = "th" if r == 0 else "td"
        cells = "".join(
            f"<{tag}>{html.escape(c or '').replace(chr(10), '<br>')}</{tag}>" for c in row
        )
        out.append(f"<tr>{cells}</tr>")
    out.append("</table>")
    return "".join(out)


def _image_items(pdf_doc, index: int, page_height: float, budget: list[int]) -> list[Item]:
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c

    items: list[Item] = []
    page = pdf_doc[index]
    try:
        for obj in page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,), max_depth=3):
            if budget[0] <= 0:
                break
            try:
                left, bottom, right, top = obj.get_bounds()
                bitmap = obj.get_bitmap(render=True)
                pil = bitmap.to_pil()
            except (pdfium.PdfiumError, ValueError, OSError):
                continue
            if min(pil.size) < MIN_IMAGE_SIDE or pil.width * pil.height > 40_000_000:
                continue
            buf = io.BytesIO()
            if pil.mode not in ("RGB", "L", "RGBA"):
                pil = pil.convert("RGB")
            if pil.mode == "RGB" and pil.width * pil.height > 250_000:
                pil.save(buf, "JPEG", quality=88)
                mime = "image/jpeg"
            else:
                pil.save(buf, "PNG")
                mime = "image/png"
            width_px = max(1, round((right - left) * 96 / 72))
            data = base64.b64encode(buf.getvalue()).decode("ascii")
            items.append(Item(page_height - top, "image",
                              html=f'<p><img src="data:{mime};base64,{data}" width="{width_px}"></p>'))
            budget[0] -= 1
    finally:
        page.close()
    return items


def extract(path, ctx: Context, pages_spec: str = "", want_images: bool = True) -> PdfContent:
    import pdfplumber

    pdf_doc = open_pdf(path)  # friendly errors for passwords / damage
    try:
        n = len(pdf_doc)
        if n == 0:
            raise ConversionError("This PDF has no pages.")
        try:
            selected = parse_page_range(pages_spec, n)
        except ValueError as exc:
            raise ConversionError(f"Page range problem: {exc}") from exc

        content = PdfContent(page_count=len(selected))
        sizes: Counter = Counter()
        budget = [MAX_IMAGES]
        try:
            plumber = pdfplumber.open(str(path))
        except Exception as exc:  # pdfminer raises many exception types
            raise ConversionError("This PDF could not be read. It may be damaged.") from exc
        with plumber:
            for k, idx in enumerate(selected):
                ctx.progress(0.05 + 0.6 * k / len(selected), f"Reading page {idx + 1}")
                page = plumber.pages[idx]
                items: list[Item] = []
                try:
                    tables = page.find_tables()
                except Exception:  # noqa: BLE001 - table detection is best effort
                    tables = []
                boxes = [t.bbox for t in tables]
                for t in tables:
                    try:
                        items.append(Item(t.bbox[1], "table", html=_table_html(t.extract())))
                    except Exception:  # noqa: BLE001
                        continue
                text_page = page.filter(lambda o, b=boxes: o.get("object_type") != "char"
                                        or not _inside(o, b)) if boxes else page
                char_count = 0
                for ln in text_page.extract_text_lines(return_chars=True, strip=True):
                    chars = [c for c in ln.get("chars", []) if c.get("text", "").strip()]
                    if not chars or not ln["text"].strip():
                        continue
                    char_count += len(chars)
                    size = round(sorted(c["size"] for c in chars)[len(chars) // 2], 1)
                    sizes[size] += len(chars)
                    bold = sum(_is_bold(c.get("fontname", "")) for c in chars) >= 0.9 * len(chars)
                    items.append(Item(ln["top"], "line", Line(ln["text"], ln["top"], ln["bottom"],
                                                               ln["x0"], size, bold)))
                if want_images:
                    items.extend(_image_items(pdf_doc, idx, float(page.height), budget))
                has_images = bool(page.images)
                if char_count < 10 and (has_images or not items):
                    content.scanned_pages.append(idx)
                items.sort(key=lambda it: it.top)
                content.pages.append(items)
                content.page_heights.append(float(page.height))
                page.flush_cache() if hasattr(page, "flush_cache") else None
        if budget[0] <= 0:
            ctx.warn(f"Only the first {MAX_IMAGES} pictures were included.")
        if sizes:
            content.body_size = sizes.most_common(1)[0][0]
        _drop_headers_footers(content)
        return content
    finally:
        pdf_doc.close()


def _norm(text: str) -> str:
    return re.sub(r"\d+", "#", text.strip().lower())


def _edge_lines(items: list[Item], height: float) -> list[Item]:
    """Lines in the top or bottom 9 % of the page, where headers and footers live."""
    return [it for it in items if it.kind == "line"
            and (it.line.bottom < height * 0.09 or it.line.top > height * 0.91)]


def _drop_headers_footers(content: PdfContent) -> None:
    """Remove page numbers and text repeated at the top or bottom of most pages."""
    pages = content.pages
    if not pages:
        return
    edge_counts: Counter = Counter()
    for items, height in zip(pages, content.page_heights, strict=True):
        edge_counts.update({_norm(it.line.text) for it in _edge_lines(items, height)})
    threshold = max(3, int(len(pages) * 0.5)) if len(pages) >= 3 else None
    for i, items in enumerate(pages):
        edge = {id(it) for it in _edge_lines(items, content.page_heights[i])}
        keep = []
        for it in items:
            if it.kind == "line" and id(it) in edge:
                text = it.line.text
                if PAGE_NUMBER_RE.match(text):
                    continue
                if threshold and edge_counts[_norm(text)] >= threshold:
                    continue
            keep.append(it)
        pages[i] = keep


def to_html(content: PdfContent) -> str:
    """Turn positioned lines into headings, paragraphs and lists."""
    body = content.body_size
    heading_sizes = sorted(
        {it.line.size for items in content.pages for it in items
         if it.kind == "line" and it.line.size >= body * 1.18},
        reverse=True,
    )
    level_for = {s: min(i + 1, 4) for i, s in enumerate(heading_sizes[:4])}
    for s in heading_sizes[4:]:
        level_for[s] = 4

    out: list[str] = []
    para: list[str] = []
    para_bold = False
    list_items: list[str] = []
    list_tag = ""
    prev: Line | None = None

    def flush_para():
        nonlocal para, para_bold
        if para:
            text = html.escape(" ".join(para))
            out.append(f"<p><b>{text}</b></p>" if para_bold else f"<p>{text}</p>")
        para = []
        para_bold = False

    def flush_list():
        nonlocal list_items, list_tag
        if list_items:
            out.append(f"<{list_tag}>" + "".join(f"<li>{html.escape(t)}</li>" for t in list_items)
                       + f"</{list_tag}>")
        list_items = []
        list_tag = ""

    for items in content.pages:
        prev = None  # page break ends a paragraph only if spacing says so (see below)
        for it in items:
            if it.kind != "line":
                flush_para()
                flush_list()
                out.append(it.html)
                prev = None
                continue
            ln = it.line
            text = ln.text.strip()
            height = max(1.0, ln.bottom - ln.top)
            gap_break = prev is None or (ln.top - prev.bottom) > 0.75 * height
            if ln.size in level_for and len(text) < 200:
                flush_para()
                flush_list()
                level = level_for[ln.size]
                if out and out[-1].startswith(f"<h{level}>") and prev is not None and not gap_break:
                    out[-1] = out[-1][:-5] + " " + html.escape(text) + f"</h{level}>"
                else:
                    out.append(f"<h{level}>{html.escape(text)}</h{level}>")
                prev = ln
                continue
            bm = BULLET_RE.match(text)
            nm = NUMBERED_RE.match(text) if not bm else None
            if bm or nm:
                flush_para()
                tag = "ul" if bm else "ol"
                if list_tag and list_tag != tag:
                    flush_list()
                list_tag = tag
                list_items.append((bm or nm).group(2))
                prev = ln
                continue
            if list_items and not gap_break and prev is not None and ln.x0 > prev.x0 - 2:
                list_items[-1] += " " + text  # continuation of a wrapped list item
                prev = ln
                continue
            flush_list()
            if gap_break or (para and ln.bold != para_bold):
                flush_para()
            if para and para[-1].endswith("-") and text[:1].islower():
                para[-1] = para[-1][:-1] + text
            else:
                if not para:
                    para_bold = ln.bold
                para.append(text)
            prev = ln
    flush_para()
    flush_list()
    return "\n".join(out)


def read_pdf(path, ctx: Context, pages_spec: str = "",
             want_images: bool = True) -> tuple[HtmlDoc, PdfContent]:
    content = extract(path, ctx, pages_spec, want_images)
    n_scanned = len(content.scanned_pages)
    if n_scanned and n_scanned < content.page_count:
        ctx.warn(
            f"{n_scanned} page(s) look like scanned pictures; text on them can't be read "
            "(reading text from pictures, called OCR, isn't supported yet)."
        )
    return HtmlDoc(to_html(content), path.stem), content
