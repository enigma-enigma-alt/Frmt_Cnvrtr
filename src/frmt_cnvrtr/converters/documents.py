"""Document conversions between PDF, DOCX, Markdown, plain text and HTML.

Every source is first read into sanitised HTML (doc_read / pdf_text), then
written out in the target format (doc_write / html_to_docx).
"""

from __future__ import annotations

import io

from frmt_cnvrtr.converters import doc_read, doc_write, pdf_text
from frmt_cnvrtr.converters.pdf_images import page_options
from frmt_cnvrtr.core.registry import Context, ConversionError, Converter, Option, Request, register

SOURCES = ("txt", "md", "html", "docx", "pdf")
TARGETS = ("txt", "md", "html", "docx", "pdf")

QUALITY = {
    ("txt", "md"): "high", ("txt", "html"): "high", ("txt", "docx"): "high", ("txt", "pdf"): "high",
    ("md", "html"): "high", ("md", "txt"): "good", ("md", "docx"): "good", ("md", "pdf"): "good",
    ("html", "md"): "good", ("html", "txt"): "good", ("html", "docx"): "good", ("html", "pdf"): "good",
    ("docx", "md"): "good", ("docx", "html"): "good", ("docx", "txt"): "good", ("docx", "pdf"): "medium",
    ("pdf", "txt"): "good", ("pdf", "md"): "good", ("pdf", "html"): "good", ("pdf", "docx"): "basic",
}

NOTES = {
    ("pdf", "docx"): "text, tables and pictures; not the exact page layout",
    ("pdf", "txt"): "scanned PDFs have no readable text",
    ("pdf", "md"): "headings are guessed from text size; no pictures",
    ("pdf", "html"): "headings are guessed from text size",
    ("docx", "pdf"): "page layout and fonts are approximate",
    ("docx", "md"): "no pictures; headers and footers are dropped",
    ("docx", "txt"): "headers and footers are dropped",
    ("docx", "html"): "headers and footers are dropped",
    ("html", "pdf"): "simple styling only; online images are not downloaded",
    ("html", "docx"): "online images are not downloaded",
    ("md", "txt"): "formatting marks are removed",
}

READERS = {"txt": doc_read.read_txt, "md": doc_read.read_md, "html": doc_read.read_html,
           "docx": doc_read.read_docx}

PDF_TO_DOCX_WARNING = (
    "PDF → Word keeps the text, tables and pictures, but not the exact page layout "
    "(columns, positions, fonts). Please check the result."
)


@register
class DocumentConverter(Converter):
    id = "documents"
    sources = frozenset(SOURCES)
    targets = frozenset(TARGETS)

    def quality(self, source: str, target: str) -> str:
        return QUALITY.get((source, target), "good")

    def note(self, source: str, target: str) -> str:
        return NOTES.get((source, target), "")

    def options(self, source: str, target: str) -> list[Option]:
        opts: list[Option] = []
        if source == "pdf":
            opts += page_options()
        if target == "pdf":
            opts.append(Option("page_size", "Page size", "choice", doc_write.default_page_size(),
                               choices=doc_write.PAGE_SIZES))
        return opts

    def convert(self, req: Request, ctx: Context) -> None:
        src, tgt = req.source_format, req.target_format
        ctx.progress(0.03, "Reading")
        page_images: list[bytes] = []
        if src == "pdf":
            doc, content = pdf_text.read_pdf(
                req.source, ctx, str(req.options.get("pages", "")), want_images=tgt in ("docx", "html")
            )
            if content.scanned_pages and len(content.scanned_pages) == content.page_count:
                if tgt != "docx":
                    raise ConversionError(
                        "This PDF has no text that can be selected — it looks like scanned pages "
                        "(pictures of paper). Reading text from pictures (OCR) isn't supported yet. "
                        "You can convert it to images instead."
                    )
                ctx.warn("This PDF looks like scanned pages, so each page was added to the Word "
                         "file as a picture. The text can't be edited.")
                page_images = _render_pages(req, content, ctx)
                doc.body = ""
            elif tgt == "docx":
                ctx.warn(PDF_TO_DOCX_WARNING)
        else:
            doc = READERS[src](req.source, ctx)

        ctx.progress(0.7, "Writing")
        out = ctx.output_path()
        if tgt == "html":
            doc_write.write_html(doc, out, ctx)
        elif tgt == "md":
            doc_write.write_md(doc, out, ctx)
        elif tgt == "txt":
            doc_write.write_txt(doc, out, ctx)
        elif tgt == "pdf":
            doc_write.write_pdf(doc, out, ctx, str(req.options.get("page_size", "a4")))
        elif tgt == "docx":
            from frmt_cnvrtr.converters.html_to_docx import write_docx

            write_docx(doc, out, ctx, page_images)
        ctx.progress(1.0, "Done")


def _render_pages(req: Request, content, ctx: Context) -> list[bytes]:
    from frmt_cnvrtr.converters.pdf_images import open_pdf

    pdf = open_pdf(req.source)
    images = []
    try:
        for k, idx in enumerate(content.scanned_pages):
            ctx.progress(0.4 + 0.3 * k / len(content.scanned_pages), f"Copying page {idx + 1}")
            page = pdf[idx]
            try:
                pil = page.render(scale=150 / 72).to_pil()
            finally:
                page.close()
            buf = io.BytesIO()
            pil.convert("RGB").save(buf, "JPEG", quality=85)
            images.append(buf.getvalue())
    finally:
        pdf.close()
    return images
