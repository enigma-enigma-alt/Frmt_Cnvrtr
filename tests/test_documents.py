import itertools
from pathlib import Path

import pdfplumber
import pytest
from bs4 import BeautifulSoup
from docx import Document

from fixtures.samples import (
    TITLE,
    UNICODE_WORD,
    make_docx,
    make_html,
    make_md,
    make_scanned_pdf,
    make_structured_pdf,
    make_txt,
)
from frmt_cnvrtr.core.formats import FORMATS
from frmt_cnvrtr.core.runner import run_job

MAKERS = {
    "txt": make_txt, "md": make_md, "html": make_html, "docx": make_docx, "pdf": make_structured_pdf,
}
DOC_FORMATS = list(MAKERS)


def read_output(path: Path) -> str:
    """Extract plain text from any output so we can check the content survived."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with pdfplumber.open(path) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages)
    if suffix == ".docx":
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        for t in doc.tables:
            parts += [c.text for row in t.rows for c in row.cells]
        return "\n".join(parts)
    return path.read_text(encoding="utf-8")


def make_source(fmt: str, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return MAKERS[fmt](folder / f"report file ü{FORMATS[fmt].ext}")


PAIRS = [(s, d) for s, d in itertools.product(DOC_FORMATS, DOC_FORMATS) if s != d]


@pytest.mark.parametrize("src,dst", PAIRS)
def test_every_document_pair(tmp_path, src, dst):
    source = make_source(src, tmp_path / "in")
    r = run_job(source, dst, tmp_path / "out", inline=True)
    assert r.status == "ok", r.error
    (out,) = r.outputs
    assert out.suffix == FORMATS[dst].ext
    text = read_output(out)
    assert TITLE in text, text[:300]
    assert UNICODE_WORD in text


def test_documents_in_separate_process_write_pdf(tmp_path):
    """PDF writing needs Qt in the worker process; check that path works too."""
    source = make_source("md", tmp_path / "in")
    r = run_job(source, "pdf", tmp_path / "out")
    assert r.status == "ok", r.error
    assert TITLE in read_output(r.outputs[0])


# ---- structure is preserved ------------------------------------------------

def test_md_to_docx_structure(tmp_path):
    r = run_job(make_source("md", tmp_path / "in"), "docx", tmp_path, inline=True)
    doc = Document(str(r.outputs[0]))
    styles = [(p.style.name, p.text) for p in doc.paragraphs]
    assert ("Heading 1", TITLE) in styles
    assert ("Heading 2", "Highlights") in styles
    assert any(s.startswith("List Bullet") and t == "First point" for s, t in styles)
    assert any(s.startswith("List Bullet 2") and t == "Nested point" for s, t in styles)
    assert any(s.startswith("List Number") and t == "Step one" for s, t in styles)
    assert len(doc.tables) == 1 and doc.tables[0].cell(2, 1).text == "200"
    assert len(doc.inline_shapes) == 1
    bold = [run.text for p in doc.paragraphs for run in p.runs if run.bold]
    assert UNICODE_WORD in bold
    assert any("hyperlink" in rel.reltype for rel in doc.part.rels.values())


def test_html_is_sanitised(tmp_path):
    r = run_job(make_source("html", tmp_path / "in"), "md", tmp_path / "md", inline=True)
    md = r.outputs[0].read_text(encoding="utf-8")
    assert "alert" not in md and "evil" not in md and "javascript" not in md
    assert any("online image" in w for w in r.warnings)
    r = run_job(make_source("html", tmp_path / "in2"), "docx", tmp_path / "docx", inline=True)
    doc = Document(str(r.outputs[0]))
    assert len(doc.inline_shapes) == 1  # local logo only: no remote, nothing outside the folder


def test_html_output_is_self_contained(tmp_path):
    r = run_job(make_source("md", tmp_path / "in"), "html", tmp_path, inline=True)
    soup = BeautifulSoup(r.outputs[0].read_text(encoding="utf-8"), "html.parser")
    assert soup.title.string == "report file ü"
    (img,) = soup.find_all("img")
    assert img["src"].startswith("data:image/png;base64,")
    assert soup.find("table") is not None


def test_docx_to_md(tmp_path):
    r = run_job(make_source("docx", tmp_path / "in"), "md", tmp_path, inline=True)
    md = r.outputs[0].read_text(encoding="utf-8")
    assert f"# {TITLE}" in md
    assert "## Highlights" in md
    assert "- First point" in md
    assert "| Region | Sales |" in md
    assert f"**{UNICODE_WORD}**" in md
    assert any("picture" in w for w in r.warnings)
    assert "Confidential header" not in md


def test_md_to_txt(tmp_path):
    r = run_job(make_source("md", tmp_path / "in"), "txt", tmp_path, inline=True)
    txt = r.outputs[0].read_text(encoding="utf-8")
    assert "- First point" in txt
    assert "  - Nested point" in txt
    assert "1. Step one" in txt
    assert "North\t100" in txt
    assert "**" not in txt and "#" not in txt


def test_txt_in_windows_1252(tmp_path):
    src = make_txt(tmp_path / "legacy.txt", encoding="cp1252")
    r = run_job(src, "md", tmp_path, inline=True)
    assert UNICODE_WORD in r.outputs[0].read_text(encoding="utf-8")


def test_pdf_to_md_structure(tmp_path):
    r = run_job(make_source("pdf", tmp_path / "in"), "md", tmp_path, inline=True)
    md = r.outputs[0].read_text(encoding="utf-8")
    assert f"# {TITLE}" in md
    assert "grew by twelve percent this quarter across all regions." in md  # lines joined
    assert "- First point" in md
    assert "| Region | Sales |" in md
    assert "ACME Corp internal" not in md  # repeated footer removed
    assert "Closing paragraph on page 3." in md


def test_pdf_to_docx_has_table_and_warning(tmp_path):
    r = run_job(make_source("pdf", tmp_path / "in"), "docx", tmp_path, inline=True)
    assert any("exact page layout" in w for w in r.warnings)
    doc = Document(str(r.outputs[0]))
    assert len(doc.tables) == 3
    assert doc.paragraphs[0].style.name == "Heading 1"


def test_pdf_page_range(tmp_path):
    r = run_job(make_source("pdf", tmp_path / "in"), "txt", tmp_path, {"pages": "2"}, inline=True)
    txt = r.outputs[0].read_text(encoding="utf-8")
    assert "page 2." in txt and "page 1." not in txt and "page 3." not in txt


def test_scanned_pdf_to_text_explains(tmp_path):
    r = run_job(make_scanned_pdf(tmp_path / "scan.pdf"), "txt", tmp_path, inline=True)
    assert r.status == "failed"
    assert "scanned" in r.error and "OCR" in r.error


def test_scanned_pdf_to_docx_uses_page_pictures(tmp_path):
    r = run_job(make_scanned_pdf(tmp_path / "scan.pdf"), "docx", tmp_path, inline=True)
    assert r.status == "ok"
    assert any("scanned" in w for w in r.warnings)
    assert len(Document(str(r.outputs[0])).inline_shapes) == 1


def test_damaged_docx(tmp_path):
    bad = tmp_path / "bad.docx"
    bad.write_bytes(b"PK\x03\x04 not a real docx")
    r = run_job(bad, "txt", tmp_path, inline=True)
    assert r.status == "failed" and "damaged" in r.error


def test_zip_bomb_docx_refused(tmp_path):
    import zipfile

    bomb = tmp_path / "bomb.docx"
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", b"\0" * 300_000_000)
    r = run_job(bomb, "txt", tmp_path, inline=True)
    assert r.status == "failed" and "unsafe size" in r.error


def test_pdf_letter_page_size(tmp_path):
    r = run_job(make_source("txt", tmp_path / "in"), "pdf", tmp_path, {"page_size": "letter"}, inline=True)
    with pdfplumber.open(r.outputs[0]) as pdf:
        assert round(pdf.pages[0].width) == 612
