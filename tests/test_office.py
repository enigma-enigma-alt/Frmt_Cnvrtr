import csv

import pdfplumber
import pytest
from bs4 import BeautifulSoup
from openpyxl import load_workbook
from pptx import Presentation

from fixtures.samples import TITLE, UNICODE_WORD, make_csv, make_pptx, make_structured_pdf, make_xlsx
from frmt_cnvrtr.core.formats import FORMATS
from frmt_cnvrtr.core.runner import run_job
from test_documents import read_output


def _src(maker, folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    return maker(folder / name)


# ---- every pair --------------------------------------------------------------

@pytest.mark.parametrize("dst", ["csv", "pdf", "html", "md"])
def test_xlsx_to_everything(tmp_path, dst):
    r = run_job(_src(make_xlsx, tmp_path / "in", "book ü.xlsx"), dst, tmp_path / "out", inline=True)
    assert r.status == "ok", r.error
    assert all(p.suffix == FORMATS[dst].ext for p in r.outputs)
    text = "\n".join(read_output(p) for p in r.outputs)
    assert UNICODE_WORD in text and "Rent" in text
    assert "hidden value" not in text
    assert any("hidden sheet" in w for w in r.warnings)


@pytest.mark.parametrize("dst", ["xlsx", "pdf", "html", "md"])
def test_csv_to_everything(tmp_path, dst):
    r = run_job(_src(make_csv, tmp_path / "in", "data.csv"), dst, tmp_path / "out", inline=True)
    assert r.status == "ok", r.error
    (out,) = r.outputs
    if dst == "xlsx":
        ws = load_workbook(out).active
        text = " ".join(str(c.value) for row in ws.iter_rows() for c in row)
    else:
        text = read_output(out)
    assert UNICODE_WORD in text and "Semi;colon" in text


@pytest.mark.parametrize("dst", ["txt", "md", "html", "pdf"])
def test_pptx_to_everything(tmp_path, dst):
    r = run_job(_src(make_pptx, tmp_path / "in", "deck ü.pptx"), dst, tmp_path / "out", inline=True)
    assert r.status == "ok", r.error
    text = read_output(r.outputs[0])
    for expected in (TITLE, UNICODE_WORD, "Nested point", "North", "Remember to smile"):
        assert expected in text, (expected, text[:400])


def test_pdf_to_pptx(tmp_path):
    src = _src(make_structured_pdf, tmp_path / "in", "doc.pdf")
    r = run_job(src, "pptx", tmp_path, {"dpi": 72}, inline=True)
    assert r.status == "ok", r.error
    prs = Presentation(str(r.outputs[0]))
    assert len(prs.slides) == 3
    assert prs.slide_width == int(595.28 * 12700) or abs(prs.slide_width - 595 * 12700) < 12700 * 2
    assert any("picture" in w for w in r.warnings)
    r = run_job(src, "pptx", tmp_path / "range", {"pages": "2-3", "dpi": 72}, inline=True)
    assert len(Presentation(str(r.outputs[0])).slides) == 2


# ---- details ---------------------------------------------------------------------

def test_xlsx_to_csv_one_file_per_sheet(tmp_path):
    r = run_job(_src(make_xlsx, tmp_path / "in", "book.xlsx"), "csv", tmp_path, inline=True)
    assert [p.name for p in r.outputs] == ["book - Sales.csv", "book - Costs 2026.csv"]
    raw = r.outputs[0].read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM so Excel shows ü correctly
    rows = list(csv.reader(r.outputs[0].read_text(encoding="utf-8-sig").splitlines()))
    assert rows[0] == ["Region", "Amount", "Date", "Code", "Note"]
    assert rows[1] == ["Zürich", "1200.5", "2026-03-01", "007", "a | pipe"]
    assert rows[2][2] == "2026-03-02 14:30:00"
    assert len(rows) == 3  # empty used range trimmed


def test_csv_semicolon_and_tab_options(tmp_path):
    src = _src(make_xlsx, tmp_path / "in", "book.xlsx")
    r = run_job(src, "csv", tmp_path / "semi", {"delimiter": ";", "encoding": "utf-8"}, inline=True)
    first = r.outputs[0].read_bytes()
    assert not first.startswith(b"\xef\xbb\xbf")
    assert first.decode("utf-8").startswith("Region;Amount;Date")


def test_csv_to_xlsx_types(tmp_path):
    r = run_job(_src(make_csv, tmp_path / "in", "data.csv"), "xlsx", tmp_path, inline=True)
    ws = load_workbook(r.outputs[0]).active
    assert ws["A1"].font.bold
    assert ws["B2"].value == 1200.5  # a real number
    assert ws["C2"].value == "007"  # leading zero kept as text
    assert ws["C3"].value == "0123456789012345678"  # long ID kept as text
    assert ws["A4"].value == "Semi;colon"


def test_csv_in_windows_1252(tmp_path):
    src = make_csv(tmp_path / "legacy.csv", delimiter=",", encoding="cp1252")
    r = run_job(src, "xlsx", tmp_path, inline=True)
    assert load_workbook(r.outputs[0]).active["A2"].value == UNICODE_WORD


def test_xlsx_to_md_escapes_pipes(tmp_path):
    r = run_job(_src(make_xlsx, tmp_path / "in", "book.xlsx"), "md", tmp_path, inline=True)
    md = r.outputs[0].read_text(encoding="utf-8")
    assert "## Sales" in md and "## Costs 2026" in md
    assert "a \\| pipe" in md


def test_wide_sheet_pdf_is_landscape(tmp_path):
    src = tmp_path / "wide.csv"
    header = ",".join(f"Col{i}" for i in range(12))
    src.write_text(header + "\n" + ",".join("x" * 12) + "\n", encoding="utf-8")
    r = run_job(src, "pdf", tmp_path, {"page_size": "a4"}, inline=True)
    with pdfplumber.open(r.outputs[0]) as pdf:
        page = pdf.pages[0]
        assert page.width > page.height


def test_pptx_html_has_picture_and_slides(tmp_path):
    r = run_job(_src(make_pptx, tmp_path / "in", "deck.pptx"), "html", tmp_path, inline=True)
    soup = BeautifulSoup(r.outputs[0].read_text(encoding="utf-8"), "html.parser")
    headings = [h.get_text() for h in soup.find_all("h2")]
    assert headings == [f"Slide 1: {TITLE}", "Slide 2: Highlights", "Slide 3: Numbers"]
    assert len(soup.find_all("img")) == 1
    assert any("handout" in w for w in r.warnings)


def test_pptx_pdf_one_page_per_slide(tmp_path):
    r = run_job(_src(make_pptx, tmp_path / "in", "deck.pptx"), "pdf", tmp_path, inline=True)
    with pdfplumber.open(r.outputs[0]) as pdf:
        assert len(pdf.pages) == 3


def test_pptx_notes_can_be_left_out(tmp_path):
    r = run_job(_src(make_pptx, tmp_path / "in", "deck.pptx"), "txt", tmp_path, {"notes": False}, inline=True)
    assert "Remember to smile" not in r.outputs[0].read_text(encoding="utf-8")


def test_pptx_md_nested_bullets(tmp_path):
    r = run_job(_src(make_pptx, tmp_path / "in", "deck.pptx"), "md", tmp_path, inline=True)
    md = r.outputs[0].read_text(encoding="utf-8")
    assert "- First point" in md
    assert "  - Nested point" in md


@pytest.mark.parametrize("ext,word", [(".xlsx", "Excel"), (".pptx", "PowerPoint")])
def test_damaged_office_files(tmp_path, ext, word):
    import zipfile

    bad = tmp_path / f"bad{ext}"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("junk.txt", "not office")
    r = run_job(bad, "pdf" if ext == ".pptx" else "csv", tmp_path, inline=True)
    assert r.status == "failed" and word in r.error


def test_csv_to_xlsx_freezes_header(tmp_path):
    r = run_job(_src(make_csv, tmp_path / "in", "data.csv"), "xlsx", tmp_path, inline=True)
    ws = load_workbook(r.outputs[0]).active
    assert ws.freeze_panes == "A2"
    assert ws.max_row == 4
