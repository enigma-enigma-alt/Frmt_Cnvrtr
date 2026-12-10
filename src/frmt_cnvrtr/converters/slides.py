"""PowerPoint conversions.

PPTX → TXT / Markdown / HTML / PDF reads the slides' text, tables, pictures and
speaker notes with python-pptx. There is no free engine that can *draw* slides
exactly as PowerPoint does, so PDF/HTML output is a readable handout (one page
per slide), not a visual copy — the app says so with a warning.

PDF → PPTX puts each PDF page on a slide as a picture.
"""

from __future__ import annotations

import base64
import html
import io

from frmt_cnvrtr.converters import doc_write
from frmt_cnvrtr.converters.doc_read import HtmlDoc
from frmt_cnvrtr.converters.pdf_images import open_pdf, page_options
from frmt_cnvrtr.core.naming import parse_page_range
from frmt_cnvrtr.core.registry import Context, ConversionError, Converter, Option, Request, register

EMU_PER_POINT = 12700
MAX_SLIDE_IMAGE_BYTES = 20_000_000
LOOKS_DIFFERENT_WARNING = (
    "The slides were turned into a readable handout (text, tables and pictures, one slide per "
    "page). It will not look like the slides in PowerPoint."
)


def _shapes_in_order(shapes):
    def key(s):
        return (s.top if s.top is not None else 0, s.left if s.left is not None else 0)

    return sorted(shapes, key=key)


class _SlideReader:
    def __init__(self, ctx: Context, want_images: bool) -> None:
        self.ctx = ctx
        self.want_images = want_images
        self.charts = 0
        self.images_skipped = 0

    def shape_html(self, shape, out: list[str]) -> None:
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        stype = shape.shape_type
        if stype == MSO_SHAPE_TYPE.GROUP:
            for sub in _shapes_in_order(shape.shapes):
                self.shape_html(sub, out)
            return
        if getattr(shape, "has_chart", False) and shape.has_chart:
            self.charts += 1
            out.append("<p><i>[chart]</i></p>")
            return
        if getattr(shape, "has_table", False) and shape.has_table:
            rows = []
            for r, row in enumerate(shape.table.rows):
                tag = "th" if r == 0 else "td"
                rows.append(
                    "<tr>"
                    + "".join(f"<{tag}>{html.escape(cell.text)}</{tag}>" for cell in row.cells)
                    + "</tr>"
                )
            out.append("<table>" + "".join(rows) + "</table>")
            return
        if stype == MSO_SHAPE_TYPE.PICTURE or hasattr(shape, "image"):
            if not self.want_images:
                return
            try:
                image = shape.image
                blob, mime = image.blob, image.content_type
            except (AttributeError, KeyError, ValueError):
                self.images_skipped += 1
                return
            if (
                len(blob) > MAX_SLIDE_IMAGE_BYTES
                or not mime.startswith("image/")
                or "x-wmf" in mime
                or "x-emf" in mime
            ):
                self.images_skipped += 1
                return
            width_px = int((shape.width or 0) / EMU_PER_POINT * 96 / 72) or ""
            b64 = base64.b64encode(blob).decode("ascii")
            out.append(f'<p><img src="data:{mime};base64,{b64}" width="{width_px}"></p>')
            return
        if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
            self.text_frame_html(shape.text_frame, out, is_body=_is_body_placeholder(shape))

    @staticmethod
    def text_frame_html(frame, out: list[str], is_body: bool) -> None:
        items: list[tuple[int, str]] = []
        for para in frame.paragraphs:
            text = "".join(run.text for run in para.runs) or para.text
            if not text.strip():
                continue
            items.append((para.level, text.strip()))
        if not items:
            return
        if is_body or any(level > 0 for level, _ in items):
            out.append(_nested_list(items))
        else:
            out.extend(f"<p>{html.escape(t)}</p>" for _, t in items)


def _is_body_placeholder(shape) -> bool:
    if not getattr(shape, "is_placeholder", False):
        return False
    try:
        from pptx.enum.shapes import PP_PLACEHOLDER

        return shape.placeholder_format.type in (PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.OBJECT)
    except (ValueError, AttributeError):
        return False


def _nested_list(items: list[tuple[int, str]]) -> str:
    out = ["<ul>"]
    depth = 0
    first = True
    for level, text in items:
        level = max(0, min(level, 5))
        if first:
            first = False
        elif level > depth:
            pass
        else:
            out.append("</li>")
        while depth < level:
            out.append("<ul>")
            depth += 1
        while depth > level:
            out.append("</ul></li>")
            depth -= 1
        out.append(f"<li>{html.escape(text)}")
    out.append("</li>")
    while depth > 0:
        out.append("</ul></li>")
        depth -= 1
    out.append("</ul>")
    return "".join(out)


def read_pptx(path, ctx: Context, want_images: bool, notes: bool, page_breaks: bool) -> HtmlDoc:
    from pptx import Presentation

    from frmt_cnvrtr.core.safety import check_zip_container

    check_zip_container(path)
    try:
        prs = Presentation(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ConversionError(
            "This PowerPoint file could not be read. It may be damaged, password-protected, or in "
            "the older .ppt format. Try re-saving it as .pptx in PowerPoint."
        ) from exc
    reader = _SlideReader(ctx, want_images)
    parts: list[str] = []
    slides = list(prs.slides)
    for n, slide in enumerate(slides, 1):
        ctx.progress(0.05 + 0.6 * n / max(1, len(slides)), f"Reading slide {n}")
        title_shape = slide.shapes.title
        title = (
            title_shape.text_frame.text.strip()
            if title_shape is not None and title_shape.has_text_frame
            else ""
        )
        style = ' style="page-break-before: always"' if page_breaks and n > 1 else ""
        heading = f"Slide {n}" + (f": {title}" if title else "")
        parts.append(f"<h2{style}>{html.escape(heading)}</h2>")
        for shape in _shapes_in_order(slide.shapes):
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            reader.shape_html(shape, parts)
        if notes and slide.has_notes_slide:
            text = (
                slide.notes_slide.notes_text_frame.text.strip() if slide.notes_slide.notes_text_frame else ""
            )
            if text:
                parts.append("<p><b>Speaker notes:</b></p>")
                parts.extend(
                    f"<p><i>{html.escape(line)}</i></p>" for line in text.splitlines() if line.strip()
                )
    if not slides:
        raise ConversionError("This presentation has no slides.")
    if reader.charts:
        ctx.warn(f"{reader.charts} chart(s) could not be converted and are shown as “[chart]”.")
    if reader.images_skipped:
        ctx.warn(f"{reader.images_skipped} picture(s) in an unsupported format were left out.")
    return HtmlDoc("\n".join(parts), path.stem)


@register
class PptxConverter(Converter):
    id = "pptx-handout"
    sources = frozenset({"pptx"})
    targets = frozenset({"txt", "md", "html", "pdf"})

    def quality(self, source: str, target: str) -> str:
        return "good" if target in ("txt", "md") else "basic"

    def note(self, source: str, target: str) -> str:
        if target in ("pdf", "html"):
            return "a readable handout, not a picture of the slides"
        return "slide text, tables and speaker notes"

    def options(self, source: str, target: str) -> list[Option]:
        opts = [Option("notes", "Include speaker notes", "bool", True)]
        if target == "pdf":
            opts.append(
                Option(
                    "page_size",
                    "Page size",
                    "choice",
                    doc_write.default_page_size(),
                    choices=doc_write.PAGE_SIZES,
                )
            )
        return opts

    def convert(self, req: Request, ctx: Context) -> None:
        tgt = req.target_format
        doc = read_pptx(
            req.source,
            ctx,
            want_images=tgt in ("html", "pdf"),
            notes=bool(req.options.get("notes", True)),
            page_breaks=tgt == "pdf",
        )
        if tgt in ("html", "pdf"):
            ctx.warn(LOOKS_DIFFERENT_WARNING)
        ctx.progress(0.7, "Writing")
        out = ctx.output_path()
        if tgt == "txt":
            doc_write.write_txt(doc, out, ctx)
        elif tgt == "md":
            doc_write.write_md(doc, out, ctx)
        elif tgt == "html":
            doc_write.write_html(doc, out, ctx)
        else:
            doc_write.write_pdf(doc, out, ctx, str(req.options.get("page_size", "a4")))
        ctx.progress(1.0, "Done")


@register
class PdfToPptxConverter(Converter):
    id = "pdf-to-pptx"
    sources = frozenset({"pdf"})
    targets = frozenset({"pptx"})

    def quality(self, source: str, target: str) -> str:
        return "basic"

    def note(self, source: str, target: str) -> str:
        return "each page becomes a picture on a slide"

    def options(self, source: str, target: str) -> list[Option]:
        return [Option("dpi", "Picture resolution", "int", 150, 72, 300, suffix=" DPI"), *page_options()]

    def convert(self, req: Request, ctx: Context) -> None:
        from pptx import Presentation
        from pptx.util import Emu

        pdf = open_pdf(req.source)
        try:
            n = len(pdf)
            try:
                pages = parse_page_range(str(req.options.get("pages", "")), n)
            except ValueError as exc:
                raise ConversionError(f"Page range problem: {exc}") from exc
            dpi = int(req.options.get("dpi", 150))
            prs = Presentation()
            first_w, first_h = pdf[pages[0]].get_size()
            # PowerPoint allows slides between 1 and 56 inches per side.
            scale = min(1.0, 56 * 72 / max(first_w, first_h))
            prs.slide_width = Emu(int(max(72, first_w * scale) * EMU_PER_POINT))
            prs.slide_height = Emu(int(max(72, first_h * scale) * EMU_PER_POINT))
            blank = prs.slide_layouts[6]
            for k, idx in enumerate(pages):
                ctx.progress(0.05 + 0.85 * k / len(pages), f"Adding page {idx + 1}")
                page = pdf[idx]
                try:
                    w, h = page.get_size()
                    pil = page.render(scale=dpi / 72).to_pil().convert("RGB")
                finally:
                    page.close()
                buf = io.BytesIO()
                pil.save(buf, "JPEG", quality=88)
                buf.seek(0)
                fit = min(prs.slide_width / (w * EMU_PER_POINT), prs.slide_height / (h * EMU_PER_POINT))
                pw, ph = int(w * EMU_PER_POINT * fit), int(h * EMU_PER_POINT * fit)
                slide = prs.slides.add_slide(blank)
                slide.shapes.add_picture(
                    buf, (prs.slide_width - pw) // 2, (prs.slide_height - ph) // 2, width=pw, height=ph
                )
        finally:
            pdf.close()
        ctx.warn(
            "Each PDF page was placed on a slide as a picture, so the text can't be edited in PowerPoint."
        )
        prs.save(str(ctx.output_path()))
        ctx.progress(1.0, "Done")
