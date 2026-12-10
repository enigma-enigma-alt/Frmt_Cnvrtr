"""Readers that turn TXT, Markdown, HTML and DOCX files into clean HTML.

HTML is the common "hub" format: every document is read into HTML, then the
writers in doc_write.py produce the requested output. The HTML is sanitised:
scripts and active content are removed, and online images are never
downloaded (the app works offline and must not contact the internet).
"""

from __future__ import annotations

import base64
import html as html_lib
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Comment

from frmt_cnvrtr.core.registry import Context, ConversionError

MAX_TEXT_BYTES = 200_000_000
MAX_IMAGE_BYTES = 30_000_000
MAX_TOTAL_IMAGE_BYTES = 300_000_000
DATA_URI_RE = re.compile(r"^data:(image/[a-z0-9.+-]+);base64,(.*)$", re.I | re.S)
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp", "image/tiff"}
REMOVE_TAGS = (
    "script", "noscript", "iframe", "frame", "frameset", "object", "embed", "applet", "link",
    "meta", "base", "svg", "math", "canvas", "video", "audio", "source", "track", "template",
    "form", "input", "button", "select", "textarea", "style", "head",
)


@dataclass
class HtmlDoc:
    """A document in hub form: sanitised HTML body content plus a title."""

    body: str
    title: str = ""
    warnings: list[str] = field(default_factory=list)

    def soup(self) -> BeautifulSoup:
        return BeautifulSoup(self.body, "html.parser")


def read_bytes_limited(path: Path, limit: int = MAX_TEXT_BYTES) -> bytes:
    size = path.stat().st_size
    if size > limit:
        raise ConversionError(
            f"This file is {size // 1_000_000} MB, which is too large to convert "
            f"(limit {limit // 1_000_000} MB)."
        )
    return path.read_bytes()


def decode_text(data: bytes) -> str:
    """Decode text in whatever encoding it uses (UTF-8, UTF-16, Windows-1252, …)."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    import locale

    # Not UTF-8: most likely saved by an older Windows program in this PC's own
    # code page (e.g. Windows-1252). Automatic detectors guess poorly on short files.
    system = locale.getencoding() or "cp1252"
    try:
        return data.decode(system)
    except (UnicodeDecodeError, LookupError):
        pass
    from charset_normalizer import from_bytes

    best = from_bytes(data[:2_000_000]).best()
    encoding = best.encoding if best else "cp1252"
    return data.decode(encoding, errors="replace")


def _title_from_path(path: Path) -> str:
    return path.stem


# ---- TXT -----------------------------------------------------------------

def text_to_html(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    parts = []
    for block in re.split(r"\n\s*\n", text):
        if not block.strip():
            continue
        lines = []
        for line in block.split("\n"):
            stripped = line.lstrip(" ")
            indent = "&nbsp;" * (len(line) - len(stripped))
            lines.append(indent + html_lib.escape(stripped))
        parts.append("<p>" + "<br>".join(lines) + "</p>")
    return "\n".join(parts)


def read_txt(path: Path, ctx: Context) -> HtmlDoc:
    text = decode_text(read_bytes_limited(path))
    return HtmlDoc(text_to_html(text), _title_from_path(path))


# ---- Markdown ------------------------------------------------------------

def markdown_to_html(text: str) -> str:
    from markdown_it import MarkdownIt

    md = MarkdownIt("commonmark", {"html": True, "breaks": False}).enable(["table", "strikethrough"])
    return md.render(text)


def read_md(path: Path, ctx: Context) -> HtmlDoc:
    text = decode_text(read_bytes_limited(path))
    doc = HtmlDoc(markdown_to_html(text), _title_from_path(path))
    return sanitise(doc, path.parent, ctx)


# ---- HTML ----------------------------------------------------------------

def read_html(path: Path, ctx: Context) -> HtmlDoc:
    data = read_bytes_limited(path)
    soup = BeautifulSoup(data, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else ""
    body = soup.body if soup.body else soup
    doc = HtmlDoc(body.decode_contents() if soup.body else str(soup), title or _title_from_path(path))
    return sanitise(doc, path.parent, ctx)


# ---- DOCX ----------------------------------------------------------------

def read_docx(path: Path, ctx: Context) -> HtmlDoc:
    import mammoth

    from frmt_cnvrtr.core.safety import check_zip_container

    check_zip_container(path)
    try:
        with path.open("rb") as fh:
            result = mammoth.convert_to_html(fh)
    except Exception as exc:  # mammoth raises various errors on damaged files
        raise ConversionError(
            "This Word file could not be read. It may be damaged, password-protected, or saved "
            "in an older format (.doc). Try re-saving it as .docx in Word."
        ) from exc
    if any(m.type == "warning" for m in result.messages):
        ctx.warn("Some Word formatting (such as colours, fonts or page layout) was simplified.")
    doc = HtmlDoc(result.value, _title_from_path(path))
    return sanitise(doc, path.parent, ctx)


# ---- sanitising ----------------------------------------------------------

def sanitise(doc: HtmlDoc, base_dir: Path, ctx: Context) -> HtmlDoc:
    """Remove active content; turn every usable image into an embedded data URI."""
    soup = doc.soup()
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    for tag in soup.find_all(REMOVE_TAGS):
        tag.decompose()

    remote = 0
    total = 0
    base_dir = base_dir.resolve()
    for tag in soup.find_all(True):
        for attr in list(tag.attrs):
            low = attr.lower()
            if low.startswith("on") or low in ("srcset", "background", "formaction", "ping"):
                del tag.attrs[attr]
        href = tag.get("href")
        if isinstance(href, str) and href.strip().lower().startswith(("javascript:", "vbscript:", "data:")):
            del tag.attrs["href"]
        if tag.name != "img":
            continue
        src = (tag.get("src") or "").strip()
        alt = tag.get("alt") or ""
        data = None
        mime = None
        m = DATA_URI_RE.match(src)
        if m:
            mime = m.group(1).lower()
            try:
                data = base64.b64decode(m.group(2), validate=False)
            except ValueError:
                data = None
        elif re.match(r"^[a-z][a-z0-9+.-]*://", src, re.I) and not src.lower().startswith("file:"):
            remote += 1
        elif src:
            local = _resolve_local(src, base_dir)
            if local is not None:
                mime = mimetypes.guess_type(local.name)[0]
                try:
                    if local.stat().st_size <= MAX_IMAGE_BYTES:
                        data = local.read_bytes()
                except OSError:
                    data = None
        if data and mime in ALLOWED_IMAGE_TYPES and len(data) <= MAX_IMAGE_BYTES \
                and total + len(data) <= MAX_TOTAL_IMAGE_BYTES:
            total += len(data)
            tag["src"] = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
        else:
            replacement = soup.new_tag("span")
            replacement.string = f"[{alt}]" if alt else ""
            tag.replace_with(replacement)
    if remote:
        ctx.warn(
            f"{remote} online image(s) were left out: {_app()} works offline and never downloads "
            "anything from the internet."
        )
    doc.body = str(soup)
    return doc


def _resolve_local(src: str, base_dir: Path) -> Path | None:
    """Only allow images inside the HTML file's own folder (and its subfolders)."""
    from urllib.parse import unquote, urlparse

    if src.lower().startswith("file:"):
        src = unquote(urlparse(src).path).lstrip("/")
    else:
        src = unquote(src.split("#")[0].split("?")[0])
    try:
        candidate = (base_dir / src).resolve()
    except (OSError, ValueError):
        return None
    if base_dir in candidate.parents and candidate.is_file():
        return candidate
    return None


def _app() -> str:
    from frmt_cnvrtr import APP_NAME

    return APP_NAME


def image_data(src: str) -> tuple[str, bytes] | None:
    """Decode a data URI produced by `sanitise`."""
    m = DATA_URI_RE.match(src or "")
    if not m:
        return None
    try:
        return m.group(1).lower(), base64.b64decode(m.group(2))
    except ValueError:
        return None
