import itertools

import pypdfium2 as pdfium
import pytest
from PIL import Image

from fixtures.samples import make_image, make_multipage_tiff, make_pdf
from frmt_cnvrtr.core.formats import FORMATS, IMAGE_FORMATS
from frmt_cnvrtr.core.runner import run_job

PIL_NAME = {"png": "PNG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF"}


def _pdf_pages(path):
    doc = pdfium.PdfDocument(str(path))
    try:
        return len(doc)
    finally:
        doc.close()


@pytest.mark.parametrize(
    "src,dst",
    [(s, d) for s, d in itertools.product(IMAGE_FORMATS, [*IMAGE_FORMATS, "pdf"]) if s != d],
)
def test_every_image_pair(tmp_path, src, dst):
    source = make_image(tmp_path / f"sample file{FORMATS[src].ext}")
    r = run_job(source, dst, tmp_path / "out", inline=True)
    assert r.status == "ok", r.error
    (out,) = r.outputs
    assert out.suffix == FORMATS[dst].ext
    if dst == "pdf":
        assert _pdf_pages(out) == 1
    else:
        with Image.open(out) as im:
            assert im.format == PIL_NAME[dst]
            assert im.size == (64, 48)


def test_transparency_to_jpeg_becomes_white_with_warning(tmp_path):
    src = make_image(tmp_path / "alpha.png", alpha=True)
    r = run_job(src, "jpeg", tmp_path, inline=True)
    assert r.status == "ok"
    assert any("Transparent" in w for w in r.warnings)
    with Image.open(r.outputs[0]) as im:
        r_, g, b = im.convert("RGB").getpixel((60, 20))
        assert min(r_, g, b) > 240


def test_transparency_kept_for_webp(tmp_path):
    src = make_image(tmp_path / "alpha.png", alpha=True)
    r = run_job(src, "webp", tmp_path, inline=True)
    assert r.status == "ok" and not r.warnings
    with Image.open(r.outputs[0]) as im:
        assert im.mode == "RGBA"
        assert im.getpixel((60, 20))[3] == 0


def test_multipage_tiff_to_pdf_keeps_pages(tmp_path):
    src = make_multipage_tiff(tmp_path / "scan.tif", pages=3)
    r = run_job(src, "pdf", tmp_path, inline=True)
    assert r.status == "ok"
    assert _pdf_pages(r.outputs[0]) == 3


def test_multipage_tiff_to_png_warns(tmp_path):
    src = make_multipage_tiff(tmp_path / "scan.tif", pages=3)
    r = run_job(src, "png", tmp_path, inline=True)
    assert r.status == "ok"
    assert any("only the first" in w for w in r.warnings)


def test_resize_and_max_side(tmp_path):
    src = make_image(tmp_path / "big.png", size=(400, 200))
    r = run_job(src, "jpeg", tmp_path, {"resize_percent": 50}, inline=True)
    with Image.open(r.outputs[0]) as im:
        assert im.size == (200, 100)
    r = run_job(src, "bmp", tmp_path / "b", {"max_side": 100}, inline=True)
    with Image.open(r.outputs[0]) as im:
        assert im.size == (100, 50)


def test_jpeg_quality_changes_size(tmp_path):
    src = tmp_path / "noise.png"
    Image.effect_noise((300, 300), 80).convert("RGB").save(src)
    lo = run_job(src, "jpeg", tmp_path / "lo", {"quality": 20}, inline=True).outputs[0]
    hi = run_job(src, "jpeg", tmp_path / "hi", {"quality": 95}, inline=True).outputs[0]
    assert lo.stat().st_size < hi.stat().st_size


def test_exif_orientation_is_applied(tmp_path):
    im = Image.new("RGB", (60, 20), "red")
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90°
    src = tmp_path / "rotated.jpg"
    im.save(src, exif=exif.tobytes())
    r = run_job(src, "png", tmp_path, inline=True)
    with Image.open(r.outputs[0]) as out:
        assert out.size == (20, 60)


def test_16bit_greyscale_png(tmp_path):
    src = tmp_path / "deep.png"
    Image.new("I;16", (32, 32), 40000).save(src)
    r = run_job(src, "jpeg", tmp_path, inline=True)
    assert r.status == "ok", r.error


def test_huge_image_is_refused(tmp_path):
    src = tmp_path / "bomb.png"
    Image.new("1", (20000, 20000)).save(src)  # 400 megapixels, tiny file
    r = run_job(src, "jpeg", tmp_path)
    assert r.status == "failed"
    assert "too large" in r.error


# ---- PDF → images ---------------------------------------------------------

@pytest.mark.parametrize("dst", [f for f in IMAGE_FORMATS if f != "tiff"])
def test_pdf_to_images_one_per_page(tmp_path, dst):
    src = make_pdf(tmp_path / "doc ü.pdf", pages=2)
    r = run_job(src, dst, tmp_path / "out", {"dpi": 72}, inline=True)
    assert r.status == "ok", r.error
    assert [p.name for p in r.outputs] == [
        f"doc ü (page 1){FORMATS[dst].ext}", f"doc ü (page 2){FORMATS[dst].ext}"
    ]
    with Image.open(r.outputs[0]) as im:
        assert im.format == PIL_NAME[dst]
        assert abs(im.width - 298) <= 2  # A6 width at 72 DPI


def test_pdf_to_tiff_is_multipage(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", pages=3)
    r = run_job(src, "tiff", tmp_path, {"dpi": 50}, inline=True)
    (out,) = r.outputs
    with Image.open(out) as im:
        assert im.n_frames == 3


def test_pdf_page_range_and_dpi(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", pages=3)
    r = run_job(src, "png", tmp_path, {"pages": "2", "dpi": 144}, inline=True)
    (out,) = r.outputs
    assert out.name == "doc.png"
    with Image.open(out) as im:
        assert abs(im.width - 596) <= 3


def test_pdf_bad_page_range(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", pages=2)
    r = run_job(src, "png", tmp_path, {"pages": "7"}, inline=True)
    assert r.status == "failed" and "Page range" in r.error


def test_damaged_pdf(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.4\nnot really")
    r = run_job(bad, "png", tmp_path, inline=True)
    assert r.status == "failed" and "damaged" in r.error
