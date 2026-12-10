"""Creates tiny, license-free sample files for tests.

Samples are generated on the fly (rather than stored as binary files) so the repo
stays small and every sample is obviously our own work.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def make_image(path: Path, size=(64, 48), mode="RGB", alpha=False) -> Path:
    im = Image.new("RGBA" if alpha else mode, size, (30, 120, 200, 255) if alpha or mode == "RGB" else 128)
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, 30, 30), fill=(250, 200, 40, 255) if im.mode in ("RGB", "RGBA") else 255)
    if alpha:
        d.rectangle((40, 0, 63, 47), fill=(0, 0, 0, 0))  # fully transparent strip
    fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
           ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF"}[path.suffix.lower()]
    if fmt in ("JPEG", "BMP") and im.mode == "RGBA":
        im = im.convert("RGB")
    im.save(path, fmt)
    return path


def make_multipage_tiff(path: Path, pages=3) -> Path:
    frames = [Image.new("RGB", (40, 30), (i * 80, 50, 100)) for i in range(pages)]
    frames[0].save(path, "TIFF", save_all=True, append_images=frames[1:])
    return path


def make_pdf(path: Path, pages=2, text="Hello PDF") -> Path:
    """A real text PDF, written with Qt (independent of the code under test)."""
    from PySide6.QtCore import QMarginsF, QRectF
    from PySide6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A6),
                                     QPageLayout.Orientation.Portrait, QMarginsF(10, 10, 10, 10)))
    writer.setResolution(72)
    painter = QPainter(writer)
    for i in range(pages):
        if i:
            writer.newPage()
        painter.drawText(QRectF(10, 10, 200, 40), f"{text} - page {i + 1}")
        painter.fillRect(QRectF(10, 60, 80, 40), 0x3366CC)
    painter.end()
    return path


# ---- documents ---------------------------------------------------------------

TITLE = "Quarterly Report"
UNICODE_WORD = "Zürich"

MARKDOWN = f"""# {TITLE}

Sales in **{UNICODE_WORD}** grew by *12 %*. See [the site](https://example.com).

## Highlights

- First point
- Second point
  - Nested point

1. Step one
2. Step two

| Region | Sales |
|---|---|
| North | 100 |
| South | 200 |

```
code block
```

![logo](logo.png)
"""

HTML = f"""<!DOCTYPE html><html><head><title>{TITLE}</title>
<script>alert('x')</script><style>p {{ color: red }}</style></head>
<body onload="evil()"><h1>{TITLE}</h1>
<p>Sales in <b>{UNICODE_WORD}</b> grew. <a href="javascript:alert(1)">bad link</a></p>
<ul><li>First point</li><li>Second point</li></ul>
<table><tr><th>Region</th><th>Sales</th></tr><tr><td>North</td><td>100</td></tr></table>
<img src="logo.png" alt="local logo">
<img src="https://example.com/tracker.png" alt="remote">
<img src="../outside.png" alt="outside">
<iframe src="https://example.com"></iframe>
</body></html>
"""

TEXT = f"""{TITLE}

Sales in {UNICODE_WORD} grew by 12 %.
This line belongs to the same paragraph.

    Indented line kept.
"""


def make_txt(path: Path, encoding="utf-8") -> Path:
    path.write_text(TEXT, encoding=encoding)
    return path


def make_md(path: Path) -> Path:
    make_image(path.parent / "logo.png", size=(120, 60))
    path.write_text(MARKDOWN, encoding="utf-8")
    return path


def make_html(path: Path) -> Path:
    make_image(path.parent / "logo.png", size=(120, 60))
    make_image(path.parent.parent / "outside.png", size=(10, 10))
    path.write_text(HTML, encoding="utf-8")
    return path


def make_docx(path: Path) -> Path:
    """A Word file built directly with python-docx."""
    from docx import Document
    from docx.shared import Inches

    doc = Document()
    doc.add_heading(TITLE, level=1)
    p = doc.add_paragraph("Sales in ")
    p.add_run(UNICODE_WORD).bold = True
    p.add_run(" grew by 12 %.")
    doc.add_heading("Highlights", level=2)
    doc.add_paragraph("First point", style="List Bullet")
    doc.add_paragraph("Second point", style="List Bullet")
    t = doc.add_table(rows=2, cols=2)
    for r, row in enumerate([("Region", "Sales"), ("North", "100")]):
        for c, val in enumerate(row):
            t.cell(r, c).text = val
    logo = make_image(path.parent / "docx_logo.png", size=(120, 60))
    doc.add_picture(str(logo), width=Inches(1.2))
    doc.sections[0].header.paragraphs[0].text = "Confidential header"
    doc.save(str(path))
    return path


def make_structured_pdf(path: Path, pages: int = 3) -> Path:
    """A text PDF with a heading, paragraphs, bullets, a table and a footer on every page."""
    from PySide6.QtCore import QMarginsF, QRectF
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4),
                                     QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    writer.setResolution(72)
    painter = QPainter(writer)
    body = QFont("Arial", 11)
    big = QFont("Arial", 22, QFont.Weight.Bold)
    for n in range(pages):
        if n:
            writer.newPage()
        y = 60
        if n == 0:
            painter.setFont(big)
            painter.drawText(QRectF(60, y, 480, 30), TITLE)
            y += 50
        painter.setFont(body)
        for line in (f"Sales in {UNICODE_WORD} grew by twelve percent this", "quarter across all regions.",
                     "", "• First point", "• Second point", ""):
            if line:
                painter.drawText(QRectF(60, y, 480, 16), line)
            y += 16
        # simple ruled table
        x0, rows, cw, rh = 60, [("Region", "Sales"), ("North", "100"), ("South", "200")], 120, 20
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                rect = QRectF(x0 + c * cw, y + r * rh, cw, rh)
                painter.drawRect(rect)
                painter.drawText(rect.adjusted(4, 3, 0, 0), val)
        y += len(rows) * rh + 20
        painter.drawText(QRectF(60, y, 480, 16), f"Closing paragraph on page {n + 1}.")
        painter.drawText(QRectF(60, 800, 480, 16), "ACME Corp internal")
        painter.drawText(QRectF(500, 800, 60, 16), str(n + 1))
    painter.end()
    return path


def make_scanned_pdf(path: Path) -> Path:
    """A PDF that contains only a picture of a page (no text layer)."""
    im = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(im).rectangle((50, 50, 550, 120), fill="black")
    im.save(path, "PDF", resolution=72)
    return path


# ---- spreadsheets and slides -------------------------------------------------

def make_xlsx(path: Path) -> Path:
    import datetime as dt

    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Region", "Amount", "Date", "Code", "Note"])
    ws.append(["Zürich", 1200.5, dt.datetime(2026, 3, 1), "007", "a | pipe"])
    ws.append(["North", 300, dt.datetime(2026, 3, 2, 14, 30), "123", "comma, inside"])
    ws["G10"] = None  # used range larger than the data
    second = wb.create_sheet("Costs 2026")
    second.append(["Item", "Cost"])
    second.append(["Rent", 900])
    hidden = wb.create_sheet("Secret")
    hidden.append(["hidden value"])
    hidden.sheet_state = "hidden"
    wb.save(str(path))
    return path


def make_csv(path: Path, delimiter=";", encoding="utf-8") -> Path:
    rows = ["Region;Amount;Code", "Zürich;1200.5;007", "North;300;0123456789012345678", '"Semi;colon";5;x']
    path.write_bytes(("\r\n".join(r.replace(";", delimiter) for r in rows) + "\r\n").encode(encoding))
    return path


def make_pptx(path: Path) -> Path:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[0])
    s1.shapes.title.text = TITLE
    s1.placeholders[1].text = f"Prepared in {UNICODE_WORD}"
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "Highlights"
    body = s2.placeholders[1].text_frame
    body.text = "First point"
    p = body.add_paragraph()
    p.text = "Nested point"
    p.level = 1
    body.add_paragraph().text = "Second point"
    s2.notes_slide.notes_text_frame.text = "Remember to smile"
    s3 = prs.slides.add_slide(prs.slide_layouts[5])
    s3.shapes.title.text = "Numbers"
    table = s3.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    for r, row in enumerate([("Region", "Sales"), ("North", "100")]):
        for c, val in enumerate(row):
            table.cell(r, c).text = val
    logo = make_image(path.parent / "slide_logo.png", size=(120, 60))
    s3.shapes.add_picture(str(logo), Inches(6), Inches(2))
    prs.save(str(path))
    return path
