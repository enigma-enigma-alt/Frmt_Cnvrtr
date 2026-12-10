"""Builds a Word (.docx) file from hub HTML using python-docx.

Supports headings, paragraphs, bold/italic/underline/strike/code, links,
bulleted and numbered lists (nested), tables (with column spans), block
quotes, preformatted text and pictures.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from frmt_cnvrtr.converters.doc_read import HtmlDoc, image_data
from frmt_cnvrtr.core.registry import Context

BLOCK = {"p", "div", "section", "article", "header", "footer", "main", "aside", "nav", "h1", "h2",
         "h3", "h4", "h5", "h6", "ul", "ol", "table", "pre", "blockquote", "figure", "figcaption",
         "hr", "dl", "dt", "dd", "address", "li"}
MAX_PICTURE_WIDTH_IN = 6.3
DOCX_IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/bmp", "image/tiff"}


class _Fmt:
    __slots__ = ("bold", "italic", "underline", "strike", "code", "sup", "sub", "link")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k, None))

    def with_(self, **kw) -> _Fmt:
        new = _Fmt(**{k: getattr(self, k) for k in self.__slots__})
        for k, v in kw.items():
            setattr(new, k, v)
        return new


INLINE_FMT = {
    "b": {"bold": True}, "strong": {"bold": True}, "i": {"italic": True}, "em": {"italic": True},
    "u": {"underline": True}, "ins": {"underline": True}, "s": {"strike": True},
    "strike": {"strike": True}, "del": {"strike": True}, "code": {"code": True},
    "kbd": {"code": True}, "tt": {"code": True}, "sup": {"sup": True}, "sub": {"sub": True},
}


class DocxBuilder:
    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.doc = Document()
        style = self.doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        self.skipped_images = 0

    # -- inline --------------------------------------------------------------
    def _add_text(self, para, text: str, fmt: _Fmt) -> None:
        if not text:
            return
        if fmt.link:
            self._add_hyperlink(para, text, fmt.link, fmt)
            return
        run = para.add_run(text)
        self._style_run(run, fmt)

    @staticmethod
    def _style_run(run, fmt: _Fmt) -> None:
        if fmt.bold:
            run.bold = True
        if fmt.italic:
            run.italic = True
        if fmt.underline:
            run.underline = True
        if fmt.strike:
            run.font.strike = True
        if fmt.sup:
            run.font.superscript = True
        if fmt.sub:
            run.font.subscript = True
        if fmt.code:
            run.font.name = "Consolas"

    def _add_hyperlink(self, para, text: str, url: str, fmt: _Fmt) -> None:
        if url.startswith("#") or not url:
            run = para.add_run(text)
            self._style_run(run, fmt)
            return
        part = para.part
        r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                              is_external=True)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), r_id)
        new_run = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "0563C1")
        rpr.append(color)
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        rpr.append(u)
        if fmt.bold:
            rpr.append(OxmlElement("w:b"))
        if fmt.italic:
            rpr.append(OxmlElement("w:i"))
        new_run.append(rpr)
        t = OxmlElement("w:t")
        t.text = text
        t.set(qn("xml:space"), "preserve")
        new_run.append(t)
        link.append(new_run)
        para._p.append(link)

    def inline(self, para, node, fmt: _Fmt, preserve: bool = False) -> None:
        for child in node.children:
            if isinstance(child, NavigableString):
                text = str(child)
                if not preserve:
                    text = re.sub(r"\s+", " ", text)
                    if not para.text:
                        text = text.lstrip()
                self._add_text(para, text, fmt)
            elif isinstance(child, Tag):
                name = child.name
                if name == "br":
                    para.add_run().add_break(WD_BREAK.LINE)
                elif name == "img":
                    self.picture(child, para)
                elif name == "a":
                    href = child.get("href") or ""
                    self.inline(para, child, fmt.with_(link=href if isinstance(href, str) else ""), preserve)
                elif name in INLINE_FMT:
                    self.inline(para, child, fmt.with_(**INLINE_FMT[name]), preserve)
                elif name in ("ul", "ol", "table"):
                    continue  # handled as blocks by the caller
                else:
                    self.inline(para, child, fmt, preserve)

    # -- pictures --------------------------------------------------------------
    def picture(self, img: Tag, para=None) -> None:
        decoded = image_data(img.get("src", ""))
        if not decoded:
            self.skipped_images += 1
            return
        mime, data = decoded
        try:
            from PIL import Image

            with Image.open(io.BytesIO(data)) as pil:
                pil.load()
                width_px = pil.width
                if mime not in DOCX_IMAGE_TYPES or pil.mode not in ("RGB", "RGBA", "L", "P", "1"):
                    buf = io.BytesIO()
                    pil.convert("RGBA" if "A" in pil.getbands() else "RGB").save(buf, "PNG")
                    data = buf.getvalue()
        except Exception:  # noqa: BLE001 - unreadable picture: skip it
            self.skipped_images += 1
            return
        declared = img.get("width")
        if isinstance(declared, str) and declared.isdigit():
            width_px = int(declared)
        width_in = min(MAX_PICTURE_WIDTH_IN, max(0.2, width_px / 96))
        target = para if para is not None else self.doc.add_paragraph()
        target.add_run().add_picture(io.BytesIO(data), width=Inches(width_in))

    # -- blocks ----------------------------------------------------------------
    def blocks(self, node, list_level: int = 0, quote: bool = False) -> None:
        pending: list = []

        def flush():
            if any((isinstance(p, Tag)) or str(p).strip() for p in pending):
                para = self.doc.add_paragraph(style="Quote" if quote else None)
                holder = BeautifulSoup("", "html.parser").new_tag("span")
                for p in pending:
                    holder.append(p.__copy__() if isinstance(p, Tag) else NavigableString(str(p)))
                self.inline(para, holder, _Fmt())
                if not para.text.strip() and not para._p.xpath(".//w:drawing"):
                    para._p.getparent().remove(para._p)
            pending.clear()

        for child in list(node.children):
            if isinstance(child, Tag) and child.name in BLOCK:
                flush()
                self.block(child, list_level, quote)
            else:
                pending.append(child)
        flush()

    def block(self, el: Tag, list_level: int, quote: bool) -> None:
        name = el.name
        if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            para = self.doc.add_heading(level=min(int(name[1]), 9))
            self.inline(para, el, _Fmt())
        elif name in ("ul", "ol"):
            self.list(el, list_level + 1, ordered=name == "ol")
        elif name == "table":
            self.table(el)
        elif name == "pre":
            para = self.doc.add_paragraph()
            self.inline(para, el, _Fmt(code=True), preserve=True)
            para.paragraph_format.space_after = Pt(6)
        elif name == "blockquote":
            self.blocks(el, list_level, quote=True)
        elif name == "hr":
            self.doc.add_paragraph("―" * 20)
        elif name in ("p", "figcaption", "dt", "dd", "address") and not _has_block_children(el):
            para = self.doc.add_paragraph(style="Quote" if quote else None)
            self.inline(para, el, _Fmt(bold=True) if name == "dt" else _Fmt())
        else:
            self.blocks(el, list_level, quote)

    def list(self, el: Tag, level: int, ordered: bool) -> None:
        base = "List Number" if ordered else "List Bullet"
        style = base if level <= 1 else f"{base} {min(level, 3)}"
        for li in el.find_all("li", recursive=False):
            para = self.doc.add_paragraph(style=style)
            self.inline(para, li, _Fmt())
            for sub in li.find_all(["ul", "ol"], recursive=False):
                self.list(sub, level + 1, ordered=sub.name == "ol")
            for tbl in li.find_all("table", recursive=False):
                self.table(tbl)

    def table(self, el: Tag) -> None:
        rows = [tr for tr in el.find_all("tr") if tr.find_parent("table") is el]
        if not rows:
            return
        grid: list[list[tuple[Tag, int]]] = []
        for tr in rows:
            cells = []
            for cell in tr.find_all(["td", "th"], recursive=False):
                try:
                    span = max(1, min(50, int(cell.get("colspan", 1))))
                except (TypeError, ValueError):
                    span = 1
                cells.append((cell, span))
            grid.append(cells)
        ncols = min(63, max(sum(s for _, s in r) for r in grid) or 1)
        table = self.doc.add_table(rows=len(grid), cols=ncols)
        table.style = "Table Grid"
        for r, cells in enumerate(grid):
            c = 0
            for cell, span in cells:
                if c >= ncols:
                    break
                target = table.cell(r, c)
                end = min(ncols - 1, c + span - 1)
                if end > c:
                    target = target.merge(table.cell(r, end))
                para = target.paragraphs[0]
                self.inline(para, cell, _Fmt(bold=True) if cell.name == "th" else _Fmt())
                c = end + 1
        self.doc.add_paragraph()


def _has_block_children(el: Tag) -> bool:
    return any(isinstance(c, Tag) and c.name in BLOCK for c in el.children)


def write_docx(doc: HtmlDoc, path: Path, ctx: Context, page_images: list[bytes] | None = None) -> None:
    builder = DocxBuilder(ctx)
    if doc.title:
        builder.doc.core_properties.title = doc.title
    soup = doc.soup()
    builder.blocks(soup)
    for n, png in enumerate(page_images or []):
        if n:
            builder.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        builder.doc.add_paragraph().add_run().add_picture(io.BytesIO(png), width=Inches(MAX_PICTURE_WIDTH_IN))
    if builder.skipped_images:
        ctx.warn(f"{builder.skipped_images} picture(s) could not be included.")
    builder.doc.save(str(path))

