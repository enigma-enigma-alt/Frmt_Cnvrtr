"""Spreadsheet conversions: XLSX ↔ CSV, and XLSX/CSV → PDF, HTML, Markdown."""

from __future__ import annotations

import csv
import datetime as dt
import html
import io
import re
from dataclasses import dataclass
from pathlib import Path

from frmt_cnvrtr.converters import doc_write
from frmt_cnvrtr.converters.doc_read import HtmlDoc, decode_text, read_bytes_limited
from frmt_cnvrtr.core.naming import safe_stem
from frmt_cnvrtr.core.registry import Context, ConversionError, Converter, Option, Request, register

EXCEL_MAX_ROWS = 1_048_576
EXCEL_MAX_COLS = 16_384
MAX_ROWS_FOR_DOCUMENTS = 20_000  # rows per sheet written to PDF/HTML/Markdown
LANDSCAPE_FROM_COLUMNS = 7

DELIMITERS = (
    (",", "Comma ( , )"),
    (";", "Semicolon ( ; ) – for Excel in many European languages"),
    ("\t", "Tab"),
)
ENCODINGS = (("utf-8-sig", "UTF-8 (opens correctly in Excel)"), ("utf-8", "UTF-8 without BOM"))


@dataclass
class Sheet:
    name: str
    rows: list[list[str]]
    truncated: bool = False


# ---- reading ---------------------------------------------------------------


def cell_text(value) -> str:
    """Show a cell value the way a person would type it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, dt.datetime):
        if value.time() == dt.time(0, 0):
            return value.date().isoformat()
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, float):
        if value.is_integer() and abs(value) < 1e15:
            return str(int(value))
        return format(value, ".15g")
    return str(value)


def _trim(rows: list[list[str]]) -> list[list[str]]:
    """Drop empty trailing rows and columns (Excel often reports a larger area than used)."""
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()
    width = 0
    for row in rows:
        for i in range(len(row) - 1, -1, -1):
            if row[i].strip():
                width = max(width, i + 1)
                break
    return [r[:width] + [""] * (width - len(r[:width])) for r in rows]


def read_xlsx(path: Path, ctx: Context, row_limit: int | None = None) -> list[Sheet]:
    import openpyxl

    from frmt_cnvrtr.core.safety import check_zip_container

    check_zip_container(path)
    try:
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - openpyxl raises many kinds
        raise ConversionError(
            "This Excel file could not be read. It may be damaged, password-protected, or in the "
            "older .xls format. Try re-saving it as .xlsx in Excel."
        ) from exc
    sheets: list[Sheet] = []
    hidden = 0
    try:
        worksheets = [ws for ws in wb.worksheets if hasattr(ws, "iter_rows")]
        for n, ws in enumerate(worksheets):
            if getattr(ws, "sheet_state", "visible") != "visible":
                hidden += 1
                continue
            ctx.progress(0.05 + 0.5 * n / max(1, len(worksheets)), f"Reading sheet “{ws.title}”")
            rows: list[list[str]] = []
            truncated = False
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                if row_limit is not None and i >= row_limit:
                    truncated = True
                    break
                if i % 5000 == 0:
                    ctx.check_cancel()
                rows.append([cell_text(v) for v in row])
            sheets.append(Sheet(ws.title, _trim(rows), truncated))
    finally:
        wb.close()
    if hidden:
        ctx.warn(f"{hidden} hidden sheet(s) were skipped.")
    if not sheets:
        raise ConversionError("This workbook has no visible sheets with data.")
    return sheets


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in (",", ";", "\t")}
        return max(counts, key=counts.get) if any(counts.values()) else ","


def read_csv(path: Path, ctx: Context, row_limit: int | None = None) -> list[Sheet]:
    text = decode_text(read_bytes_limited(path))
    delimiter = _sniff_delimiter(text[:50_000])
    csv.field_size_limit(10_000_000)
    rows: list[list[str]] = []
    truncated = False
    try:
        for i, row in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)):
            if row_limit is not None and i >= row_limit:
                truncated = True
                break
            rows.append(row)
    except csv.Error as exc:
        raise ConversionError(f"This CSV file couldn't be read: {exc}.") from exc
    return [Sheet(path.stem, _trim(rows), truncated)]


# ---- writing -----------------------------------------------------------------

_INT_RE = re.compile(r"^-?(0|[1-9]\d{0,14})$")
_FLOAT_RE = re.compile(r"^-?(0|[1-9]\d{0,14})\.\d{1,15}$")


def typed(value: str):
    """Turn number-looking text into numbers, but keep things like '007' or long IDs as text."""
    v = value.strip()
    if _INT_RE.match(v):
        return int(v)
    if _FLOAT_RE.match(v):
        return float(v)
    return value


def write_xlsx(sheets: list[Sheet], path: Path, ctx: Context) -> None:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    wb = Workbook(write_only=True)
    bold = Font(bold=True)
    for sheet in sheets:
        if len(sheet.rows) > EXCEL_MAX_ROWS:
            raise ConversionError(
                f"This file has {len(sheet.rows):,} rows; Excel allows at most {EXCEL_MAX_ROWS:,}."
            )
        width = max((len(r) for r in sheet.rows), default=0)
        if width > EXCEL_MAX_COLS:
            raise ConversionError(
                f"This file has {width:,} columns; Excel allows at most {EXCEL_MAX_COLS:,}."
            )
        ws = wb.create_sheet(title=_sheet_title(sheet.name))
        ws.freeze_panes = "A2"  # keep the header row visible (must be set before rows)
        widths = [0] * width
        for r in sheet.rows[:1000]:
            for c, v in enumerate(r):
                widths[c] = max(widths[c], len(v))
        for c, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(c + 1)].width = min(60, max(8, w + 2))
        for i, row in enumerate(sheet.rows):
            if i % 5000 == 0:
                ctx.check_cancel()
            if i == 0:
                cells = []
                for v in row:
                    cell = WriteOnlyCell(ws, value=v)
                    cell.font = bold
                    cells.append(cell)
                ws.append(cells)
            else:
                ws.append([typed(v) for v in row])
    wb.save(str(path))


def _sheet_title(name: str) -> str:
    cleaned = re.sub(r"[\[\]:*?/\\]", "_", name).strip("'") or "Sheet"
    return cleaned[:31]


def write_csv(sheet: Sheet, path: Path, delimiter: str, encoding: str) -> None:
    with path.open("w", encoding=encoding, newline="") as fh:
        writer = csv.writer(fh, delimiter=delimiter, lineterminator="\r\n")
        writer.writerows(sheet.rows)


def sheets_to_html(sheets: list[Sheet], ctx: Context) -> HtmlDoc:
    parts: list[str] = []
    for sheet in sheets:
        if len(sheets) > 1:
            parts.append(f"<h2>{html.escape(sheet.name)}</h2>")
        if not sheet.rows:
            parts.append("<p><i>(empty sheet)</i></p>")
            continue
        rows = sheet.rows
        if len(rows) > MAX_ROWS_FOR_DOCUMENTS:
            rows = rows[:MAX_ROWS_FOR_DOCUMENTS]
            sheet.truncated = True
        out = ["<table>"]
        for i, row in enumerate(rows):
            tag = "th" if i == 0 else "td"
            out.append("<tr>" + "".join(f"<{tag}>{html.escape(v)}</{tag}>" for v in row) + "</tr>")
        out.append("</table>")
        parts.append("".join(out))
        if sheet.truncated:
            ctx.warn(
                f"Sheet “{sheet.name}” is very long; only the first {MAX_ROWS_FOR_DOCUMENTS:,} rows "
                "were included."
            )
    return HtmlDoc("\n".join(parts), sheets[0].name if len(sheets) == 1 else "")


@register
class SpreadsheetConverter(Converter):
    id = "spreadsheets"
    sources = frozenset({"xlsx", "csv"})
    targets = frozenset({"xlsx", "csv", "pdf", "html", "md"})

    def quality(self, source: str, target: str) -> str:
        return "high" if target in ("xlsx", "csv") else "medium"

    def note(self, source: str, target: str) -> str:
        if source == "xlsx" and target == "csv":
            return "values only, one CSV file per sheet"
        if target in ("pdf", "html", "md"):
            return "a plain table: formulas show their saved result; no charts or colours"
        if source == "csv" and target == "xlsx":
            return "numbers become real numbers; no formatting"
        return ""

    def options(self, source: str, target: str) -> list[Option]:
        if target == "csv":
            return [
                Option("delimiter", "Separator", "choice", ",", choices=DELIMITERS),
                Option("encoding", "Text encoding", "choice", "utf-8-sig", choices=ENCODINGS),
            ]
        if target == "pdf":
            return [
                Option(
                    "page_size",
                    "Page size",
                    "choice",
                    doc_write.default_page_size(),
                    choices=doc_write.PAGE_SIZES,
                )
            ]
        return []

    def convert(self, req: Request, ctx: Context) -> None:
        src, tgt = req.source_format, req.target_format
        limit = None if tgt in ("xlsx", "csv") else MAX_ROWS_FOR_DOCUMENTS + 1
        sheets = read_xlsx(req.source, ctx, limit) if src == "xlsx" else read_csv(req.source, ctx, limit)
        ctx.progress(0.6, "Writing")
        if tgt == "xlsx":
            write_xlsx(sheets, ctx.output_path(), ctx)
        elif tgt == "csv":
            delimiter = str(req.options.get("delimiter", ","))
            encoding = str(req.options.get("encoding", "utf-8-sig"))
            for sheet in sheets:
                suffix = f" - {safe_stem(sheet.name)}" if len(sheets) > 1 else ""
                write_csv(sheet, ctx.output_path(suffix), delimiter, encoding)
        else:
            doc = sheets_to_html(sheets, ctx)
            doc.title = doc.title or req.source.stem
            if tgt == "html":
                doc_write.write_html(doc, ctx.output_path(), ctx)
            elif tgt == "md":
                _escape_pipes(doc)
                doc_write.write_md(doc, ctx.output_path(), ctx)
            else:
                width = max((len(r) for s in sheets for r in s.rows[:1]), default=0)
                doc_write.write_pdf(
                    doc,
                    ctx.output_path(),
                    ctx,
                    str(req.options.get("page_size", "a4")),
                    landscape=width >= LANDSCAPE_FROM_COLUMNS,
                    font_pt=9,
                )
        ctx.progress(1.0, "Done")


def _escape_pipes(doc: HtmlDoc) -> None:
    """A '|' inside a cell would break a Markdown table."""
    soup = doc.soup()
    for cell in soup.find_all(["td", "th"]):
        if cell.string and "|" in cell.string:
            cell.string.replace_with(cell.string.replace("|", "\\|"))
    doc.body = str(soup)
