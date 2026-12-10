"""Writers that turn hub HTML into HTML, Markdown, plain text or PDF files."""

from __future__ import annotations

import html as html_lib
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

from frmt_cnvrtr.converters.doc_read import HtmlDoc, image_data
from frmt_cnvrtr.core.registry import Context

PAGE_SIZES = (("a4", "A4"), ("letter", "Letter (US)"))

HTML_CSS = """
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 11pt; line-height: 1.5;
       max-width: 46em; margin: 2em auto; padding: 0 1em; color: #1b1d21; }
h1, h2, h3, h4 { line-height: 1.25; }
table { border-collapse: collapse; margin: 1em 0; }
th, td { border: 1px solid #c9ced6; padding: 4px 8px; vertical-align: top; }
th { background: #f0f2f5; }
img { max-width: 100%; height: auto; }
pre, code { font-family: Consolas, "Courier New", monospace; }
pre { background: #f4f5f7; padding: 8px; white-space: pre-wrap; }
blockquote { border-left: 3px solid #c9ced6; margin-left: 0; padding-left: 1em; color: #444; }
"""

# Qt's rich-text engine supports a subset of CSS.
PDF_CSS = """
body { font-family: "Segoe UI", Calibri, Arial; font-size: 11pt; }
h1 { font-size: 20pt; } h2 { font-size: 16pt; } h3 { font-size: 13pt; } h4 { font-size: 11pt; }
th { background-color: #eeeeee; font-weight: bold; }
td, th { padding: 4px; }
pre, code { font-family: Consolas, "Courier New"; }
blockquote { margin-left: 18px; color: #444444; }
a { color: #0563C1; }
"""


def default_page_size() -> str:
    """Letter in the US and a few other countries, A4 everywhere else."""
    try:
        from PySide6.QtCore import QLocale

        if QLocale.system().measurementSystem() == QLocale.MeasurementSystem.ImperialUSSystem:
            return "letter"
    except Exception:  # noqa: BLE001
        pass
    return "a4"


# ---- HTML ----------------------------------------------------------------

def write_html(doc: HtmlDoc, path: Path, ctx: Context) -> None:
    title = html_lib.escape(doc.title or path.stem)
    page = (
        "<!DOCTYPE html>\n<html>\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{title}</title>\n<style>{HTML_CSS}</style>\n</head>\n<body>\n"
        f"{doc.body}\n</body>\n</html>\n"
    )
    path.write_text(page, encoding="utf-8")


# ---- Markdown ------------------------------------------------------------

def write_md(doc: HtmlDoc, path: Path, ctx: Context) -> None:
    from markdownify import markdownify

    soup = doc.soup()
    images = soup.find_all("img")
    if images:
        ctx.warn(f"{len(images)} picture(s) were left out, because Markdown files can't contain pictures.")
        for img in images:
            img.decompose()
    md = markdownify(str(soup), heading_style="ATX", bullets="-", strong_em_symbol="*",
                     escape_underscores=False, escape_asterisks=True)
    md = re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"
    path.write_text(md, encoding="utf-8")


# ---- plain text ----------------------------------------------------------

BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "main", "aside", "nav",
              "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "figure", "figcaption",
              "address", "dl", "dt", "dd", "hr"}


def html_to_text(soup: BeautifulSoup) -> str:
    out: list[str] = []

    def inline_text(node) -> str:
        parts: list[str] = []
        for child in node.children if isinstance(node, Tag) else []:
            if isinstance(child, NavigableString):
                parts.append(str(child))
            elif child.name == "br":
                parts.append("\n")
            elif child.name in ("ul", "ol", "table") or child.name in BLOCK_TAGS:
                continue
            else:
                parts.append(inline_text(child))
        return "".join(parts)

    def clean(text: str) -> str:
        lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
        return "\n".join(lines).strip()

    def block(node, indent: int = 0) -> None:
        pending: list = []

        def flush():
            if pending:
                holder = BeautifulSoup("", "html.parser").new_tag("span")
                for p in pending:
                    holder.append(p.__copy__() if isinstance(p, Tag) else NavigableString(str(p)))
                text = clean(inline_text(holder))
                if text:
                    out.append(" " * indent + text.replace("\n", "\n" + " " * indent))
                pending.clear()

        for child in list(node.children):
            name = child.name if isinstance(child, Tag) else None
            if name in ("ul", "ol"):
                flush()
                for n, li in enumerate(child.find_all("li", recursive=False), 1):
                    marker = f"{n}. " if name == "ol" else "- "
                    text = clean(inline_text(li))
                    out.append(" " * indent + marker + text)
                    for sub in li.find_all(["ul", "ol"], recursive=False):
                        wrapper = BeautifulSoup("", "html.parser").new_tag("div")
                        wrapper.append(sub.__copy__())
                        block(wrapper, indent + 2)
                out.append("")
            elif name == "table":
                flush()
                for tr in child.find_all("tr"):
                    cells = [clean(inline_text(c)).replace("\n", " ") for c in tr.find_all(["td", "th"])]
                    out.append(" " * indent + "\t".join(cells))
                out.append("")
            elif name == "pre":
                flush()
                out.append(child.get_text().rstrip("\n"))
                out.append("")
            elif name == "hr":
                flush()
                out.append("-" * 40)
                out.append("")
            elif name in BLOCK_TAGS or name in ("li", "body", "html"):
                flush()
                has_blocks = any(
                    isinstance(c, Tag) and (c.name in BLOCK_TAGS or c.name in ("ul", "ol", "table"))
                    for c in child.children
                )
                if has_blocks:
                    block(child, indent)
                else:
                    text = clean(inline_text(child))
                    if text:
                        out.append(" " * indent + text.replace("\n", "\n" + " " * indent))
                        out.append("")
            else:
                pending.append(child)
        flush()

    block(soup)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def write_txt(doc: HtmlDoc, path: Path, ctx: Context) -> None:
    soup = doc.soup()
    images = soup.find_all("img")
    if images:
        ctx.warn(f"{len(images)} picture(s) were left out, because plain text can't contain pictures.")
        for img in images:
            img.decompose()
    path.write_text(html_to_text(soup), encoding="utf-8")


# ---- PDF (via Qt's rich-text engine) ---------------------------------------

def ensure_qt_gui():
    """The worker process has no window; create a Qt GUI object for fonts/printing.

    We use the real Windows platform: Qt's 'offscreen' mode can't find Windows fonts."""
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance()
    if app is None:
        args = ["frmt-cnvrtr-worker"]
        if sys.platform == "win32":
            args += ["-platform", "windows"]
        app = QGuiApplication(args)
    return app


MAX_IMAGE_WIDTH_PX = 640  # fits A4/Letter text width at Qt's 96 px per inch


def write_pdf(doc: HtmlDoc, path: Path, ctx: Context, page_size: str = "a4",
              landscape: bool = False, font_pt: int = 11) -> None:
    from PySide6.QtCore import QMarginsF, QUrl
    from PySide6.QtGui import QFont, QImage, QPageLayout, QPageSize, QPdfWriter, QTextDocument

    ensure_qt_gui()
    soup = doc.soup()
    resources: list[tuple[str, QImage]] = []
    for n, img in enumerate(soup.find_all("img")):
        decoded = image_data(img.get("src", ""))
        qimg = QImage.fromData(decoded[1]) if decoded else QImage()
        if qimg.isNull():
            img.decompose()
            continue
        name = f"frmt-img-{n}"
        resources.append((name, qimg))
        img["src"] = name
        width = int(img.get("width") or 0) if str(img.get("width", "")).isdigit() else 0
        width = width or qimg.width()
        if width > MAX_IMAGE_WIDTH_PX:
            width = MAX_IMAGE_WIDTH_PX
        img["width"] = str(width)
        if img.has_attr("height"):
            del img["height"]
    for table in soup.find_all("table"):
        table["border"] = "1"
        table["cellspacing"] = "0"
        table["cellpadding"] = "4"
        table["width"] = table.get("width", "100%")

    text_doc = QTextDocument()
    text_doc.setDefaultStyleSheet(PDF_CSS)
    text_doc.setDefaultFont(QFont("Segoe UI", font_pt))
    for name, qimg in resources:
        text_doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), qimg)
    text_doc.setHtml(str(soup))
    ctx.progress(0.8, "Laying out pages")

    writer = QPdfWriter(str(path))
    size_id = QPageSize.PageSizeId.Letter if page_size == "letter" else QPageSize.PageSizeId.A4
    orientation = QPageLayout.Orientation.Landscape if landscape else QPageLayout.Orientation.Portrait
    writer.setPageLayout(QPageLayout(QPageSize(size_id), orientation,
                                     QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter))
    writer.setTitle(doc.title or path.stem)
    from frmt_cnvrtr import APP_NAME

    writer.setCreator(APP_NAME)
    text_doc.print_(writer)
