"""Image ↔ image and image → PDF conversions using Pillow."""

from __future__ import annotations

from PIL import Image, ImageOps

from frmt_cnvrtr.core.formats import IMAGE_FORMATS
from frmt_cnvrtr.core.registry import (
    Context,
    ConversionError,
    Converter,
    Option,
    Request,
    register,
)
from frmt_cnvrtr.core.safety import MAX_IMAGE_PIXELS

PIL_FORMAT = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF", "pdf": "PDF"}
MULTI_PAGE_TARGETS = {"tiff", "pdf"}
NO_ALPHA_TARGETS = {"jpeg", "bmp", "pdf"}
OK_MODES = {
    "png": {"1", "L", "LA", "P", "RGB", "RGBA"},
    "jpeg": {"L", "RGB", "CMYK"},
    "webp": {"RGB", "RGBA"},
    "bmp": {"1", "L", "P", "RGB"},
    "tiff": {"1", "L", "LA", "P", "RGB", "RGBA", "CMYK"},
    "pdf": {"1", "L", "RGB", "CMYK"},
}
# Longest side of a PDF page made from an image, in inches (A4 long side).
PDF_MAX_PAGE_INCHES = 11.69

TRANSPARENCY_WARNING = "Transparent areas were filled with white, because {fmt} doesn't support transparency."


def quality_options(target: str) -> list[Option]:
    opts: list[Option] = []
    if target in ("jpeg", "webp"):
        opts.append(Option("quality", "Quality", "int", 90, 1, 100,
                           help="Higher = better-looking but bigger files.", suffix=" %"))
    if target == "webp":
        opts.append(Option("lossless", "Lossless (perfect copy, bigger file)", "bool", False))
    return opts


def resize_options() -> list[Option]:
    return [
        Option("resize_percent", "Resize", "int", 100, 1, 400, suffix=" %",
               help="100 % keeps the original size."),
        Option("max_side", "Longest side at most", "int", 0, 0, 50000, suffix=" px",
               help="0 = no limit. Images are only made smaller, never bigger."),
    ]


def _has_alpha(im: Image.Image) -> bool:
    return im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)


def _alpha_used(im: Image.Image) -> bool:
    if im.mode == "P":
        im = im.convert("RGBA")
    if im.mode not in ("RGBA", "LA", "PA"):
        return False
    lo, _ = im.getchannel("A").getextrema()
    return lo < 255


def _flatten(im: Image.Image) -> Image.Image:
    rgba = im.convert("RGBA")
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.getchannel("A"))
    return bg


def _normalise_depth(im: Image.Image) -> Image.Image:
    """16/32-bit greyscale and float images → 8-bit greyscale."""
    if im.mode.startswith("I;16"):
        im = im.convert("I")
    if im.mode in ("I", "F"):
        lo, hi = im.getextrema()
        span = (hi - lo) or 1
        im = im.point(lambda v: (v - lo) * 255.0 / span).convert("L")
    return im


def prepare(im: Image.Image, target: str, ctx: Context) -> Image.Image:
    """Convert an image to a pixel mode the target format can store."""
    im = _normalise_depth(im)
    ok = OK_MODES[target]
    if im.mode in ok and not (target in NO_ALPHA_TARGETS and _has_alpha(im)):
        return im
    if _has_alpha(im):
        if target in NO_ALPHA_TARGETS:
            if _alpha_used(im):
                ctx.warn(TRANSPARENCY_WARNING.format(fmt=target.upper()))
            return _flatten(im)
        return im.convert("RGBA") if "RGBA" in ok else im.convert("LA")
    if im.mode == "CMYK" and target in ("png", "webp", "bmp"):
        return im.convert("RGB")
    return im.convert("RGB")


def resize(im: Image.Image, opts: dict) -> Image.Image:
    pct = int(opts.get("resize_percent", 100) or 100)
    max_side = int(opts.get("max_side", 0) or 0)
    w, h = im.size
    factor = pct / 100.0
    if max_side and max(w, h) * factor > max_side:
        factor = max_side / max(w, h)
    if abs(factor - 1.0) < 1e-6:
        return im
    new = (max(1, round(w * factor)), max(1, round(h * factor)))
    if im.mode in ("P", "1"):
        im = im.convert("RGBA" if _has_alpha(im) else "RGB")
    return im.resize(new, Image.Resampling.LANCZOS)


def save(frames: list[Image.Image], path, target: str, opts: dict, info: dict | None = None) -> None:
    """Save one or more prepared frames to `path` in `target` format."""
    info = info or {}
    first, rest = frames[0], frames[1:]
    kw: dict = {}
    icc = info.get("icc_profile")
    exif = info.get("exif")
    if target == "jpeg":
        q = int(opts.get("quality", 90))
        kw.update(quality=q, optimize=True, subsampling=0 if q >= 90 else 2)
    elif target == "webp":
        kw.update(quality=int(opts.get("quality", 90)), lossless=bool(opts.get("lossless")), method=4)
    elif target == "png":
        kw.update(compress_level=6)
    elif target == "tiff":
        kw.update(compression="tiff_lzw")
    elif target == "pdf":
        dpi = info.get("pdf_resolution", 72.0)
        kw.update(resolution=dpi)
    if icc and target in ("jpeg", "webp", "png", "tiff"):
        kw["icc_profile"] = icc
    if exif and target in ("jpeg", "webp", "png", "tiff"):
        kw["exif"] = exif
    dpi = info.get("dpi")
    if dpi and target in ("jpeg", "png", "tiff", "webp"):
        kw["dpi"] = tuple(dpi)
    if rest:
        kw.update(save_all=True, append_images=rest)
    first.save(path, PIL_FORMAT[target], **kw)


def _pdf_resolution(im: Image.Image) -> float:
    """Pick a DPI so the PDF page has a sensible physical size."""
    dpi = im.info.get("dpi", (72, 72))
    try:
        base = float(dpi[0]) or 72.0
    except (TypeError, ValueError, IndexError):
        base = 72.0
    base = max(base, 72.0)
    return max(base, max(im.size) / PDF_MAX_PAGE_INCHES)


@register
class PillowImageConverter(Converter):
    id = "pillow-images"
    sources = frozenset(IMAGE_FORMATS)
    targets = frozenset(IMAGE_FORMATS) | {"pdf"}

    def quality(self, source: str, target: str) -> str:
        return "high"

    def note(self, source: str, target: str) -> str:
        if target in ("jpeg", "bmp"):
            return "transparency becomes white"
        return ""

    def options(self, source: str, target: str) -> list[Option]:
        return quality_options(target) + resize_options()

    def convert(self, req: Request, ctx: Context) -> None:
        ctx.progress(0.05, "Opening image")
        try:
            im = Image.open(req.source)
            # Check the declared size *before* decoding (Pillow alone only refuses at 2× its limit).
            if im.width * im.height > MAX_IMAGE_PIXELS:
                im.close()
                raise Image.DecompressionBombError("too many pixels")
            im.load()
        except Image.DecompressionBombError as exc:
            raise ConversionError(
                "This image is too large to open safely (over 250 megapixels)."
            ) from exc
        except (OSError, SyntaxError, ValueError) as exc:
            raise ConversionError(
                "This file could not be read as an image. It may be damaged or use an "
                "unusual variant of the format."
            ) from exc

        with im:
            n_frames = getattr(im, "n_frames", 1)
            keep_all = req.target_format in MULTI_PAGE_TARGETS and n_frames > 1
            if n_frames > 1 and not keep_all:
                ctx.warn(
                    f"This image has {n_frames} frames or pages; only the first was converted."
                )
            count = n_frames if keep_all else 1
            info = {"icc_profile": im.info.get("icc_profile"), "dpi": im.info.get("dpi")}
            frames: list[Image.Image] = []
            for i in range(count):
                ctx.progress(0.1 + 0.7 * i / count, f"Converting frame {i + 1} of {count}")
                im.seek(i)
                frame = im.copy()
                if i == 0:
                    frame = ImageOps.exif_transpose(frame)
                    exif = frame.getexif()
                    if exif:
                        info["exif"] = exif.tobytes()
                    if req.target_format == "pdf":
                        info["pdf_resolution"] = _pdf_resolution(frame)
                frame = resize(frame, req.options)
                frames.append(prepare(frame, req.target_format, ctx))

        ctx.progress(0.85, "Saving")
        save(frames, ctx.output_path(), req.target_format, req.options, info)
        ctx.progress(1.0, "Done")
