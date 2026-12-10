"""PDF pages → images, using PDFium (via pypdfium2)."""

from __future__ import annotations

import math

import pypdfium2 as pdfium

from frmt_cnvrtr.converters import images
from frmt_cnvrtr.core.formats import IMAGE_FORMATS
from frmt_cnvrtr.core.naming import parse_page_range
from frmt_cnvrtr.core.registry import (
    Context,
    ConversionError,
    Converter,
    Option,
    Request,
    register,
)
from frmt_cnvrtr.core.safety import MAX_RENDER_PIXELS


def open_pdf(path) -> pdfium.PdfDocument:
    """Open a PDF with friendly errors for the common failure cases."""
    try:
        return pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as exc:
        text = str(exc).lower()
        if "password" in text:
            raise ConversionError(
                "This PDF is password-protected. Open it in a PDF reader, save an unprotected "
                "copy, and convert that instead."
            ) from exc
        raise ConversionError("This PDF is damaged or not really a PDF file.") from exc


def page_options() -> list[Option]:
    return [
        Option("pages", "Pages", "text", "",
               help="Leave empty for all pages, or type e.g. 1-3, 5."),
    ]


@register
class PdfToImageConverter(Converter):
    id = "pdfium-pdf-to-images"
    sources = frozenset({"pdf"})
    targets = frozenset(IMAGE_FORMATS)

    def quality(self, source: str, target: str) -> str:
        return "high"

    def note(self, source: str, target: str) -> str:
        return "all pages in one file" if target == "tiff" else "one image per page"

    def options(self, source: str, target: str) -> list[Option]:
        return [
            Option("dpi", "Resolution", "int", 150, 36, 600, suffix=" DPI",
                   help="150 is good for screens, 300 for printing."),
            *page_options(),
            *images.quality_options(target),
        ]

    def convert(self, req: Request, ctx: Context) -> None:
        ctx.progress(0.02, "Opening PDF")
        doc = open_pdf(req.source)
        try:
            n = len(doc)
            if n == 0:
                raise ConversionError("This PDF has no pages.")
            try:
                pages = parse_page_range(str(req.options.get("pages", "")), n)
            except ValueError as exc:
                raise ConversionError(f"Page range problem: {exc}") from exc

            dpi = int(req.options.get("dpi", 150))
            target = req.target_format
            frames = []
            width = len(str(n))
            for k, idx in enumerate(pages):
                ctx.progress(0.05 + 0.9 * k / len(pages), f"Rendering page {idx + 1}")
                page = doc[idx]
                try:
                    w_pt, h_pt = page.get_size()
                    scale = dpi / 72.0
                    pixels = w_pt * scale * h_pt * scale
                    if pixels > MAX_RENDER_PIXELS:
                        scale *= math.sqrt(MAX_RENDER_PIXELS / pixels)
                        ctx.warn(
                            f"Page {idx + 1} is very large, so it was rendered at about "
                            f"{int(scale * 72)} DPI instead of {dpi}."
                        )
                    bitmap = page.render(scale=scale, may_draw_forms=True)
                    pil = bitmap.to_pil()
                finally:
                    page.close()
                frame = images.prepare(pil, target, ctx)
                if target == "tiff":
                    frames.append(frame)
                    continue
                suffix = "" if len(pages) == 1 else f" (page {idx + 1:0{width}d})"
                images.save([frame], ctx.output_path(suffix), target, req.options, {"dpi": (dpi, dpi)})
            if frames:
                images.save(frames, ctx.output_path(), target, req.options, {"dpi": (dpi, dpi)})
        finally:
            doc.close()
        ctx.progress(1.0, "Done")
