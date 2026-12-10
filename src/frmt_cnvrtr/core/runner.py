"""Runs one conversion safely.

Each conversion runs in a separate background process. That way:
- the window never freezes,
- Cancel can stop it immediately, even inside a slow library call,
- a damaged or malicious file that hangs or crashes the converter can't take
  the app down, and a time limit stops runaway jobs.

Output is written to a private temporary folder next to the destination and only
moved into place when the conversion has fully succeeded, so a cancelled or
failed job never leaves half-written files, and existing files are never
overwritten (a " (1)" suffix is added instead).
"""

from __future__ import annotations

import multiprocessing as mp
import os
import queue as queue_mod
import shutil
import tempfile
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from frmt_cnvrtr.core import registry
from frmt_cnvrtr.core.formats import FORMATS, detect
from frmt_cnvrtr.core.naming import safe_stem, unique_path
from frmt_cnvrtr.core.registry import Cancelled, Context, ConversionError, Request


@dataclass
class JobResult:
    status: str  # "ok", "failed", "cancelled"
    outputs: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str = ""
    details: str = ""  # technical details (traceback) for bug reports


def default_timeout(source: Path) -> float:
    """Generous time limit: 2 minutes plus 1 minute per 10 MB, at most 1 hour."""
    try:
        size_mb = source.stat().st_size / 1_000_000
    except OSError:
        size_mb = 0
    return min(3600.0, 120.0 + 6.0 * size_mb)


def _execute(req: Request, ctx: Context) -> None:
    from frmt_cnvrtr.core import safety

    safety.configure_pillow()
    conv = registry.find(req.source_format, req.target_format)
    if conv is None:
        raise ConversionError("This conversion is not supported.")
    conv.convert(req, ctx)
    if not ctx.outputs or not any(p.exists() for p in ctx.outputs):
        raise ConversionError("The conversion produced no output.")


def _friendly_unexpected(exc: BaseException) -> str:
    if isinstance(exc, MemoryError):
        return "The file is too large to convert with the memory available."
    if isinstance(exc, PermissionError):
        return "Windows refused access to a file. Is it open in another program?"
    from PIL import Image, UnidentifiedImageError

    if isinstance(exc, Image.DecompressionBombError):
        return "The image is too large to open safely."
    if isinstance(exc, UnidentifiedImageError):
        return "This file could not be read as an image. It may be damaged or not really an image."
    return f"Something unexpected went wrong ({type(exc).__name__}: {exc})."


def _child_main(req: Request, q: Any) -> None:
    """Entry point of the worker process."""
    ctx = Context(req, on_progress=lambda f, m: q.put(("progress", f, m)))
    try:
        _execute(req, ctx)
        q.put(("done", [str(p) for p in ctx.outputs if p.exists()], ctx.warnings))
    except ConversionError as exc:
        q.put(("error", str(exc), ""))
    except BaseException as exc:  # noqa: BLE001 - report everything to the parent
        q.put(("error", _friendly_unexpected(exc), traceback.format_exc()))


def run_job(
    source: Path,
    target_format: str,
    dest_dir: Path,
    options: dict[str, Any] | None = None,
    on_progress: Callable[[float, str], None] | None = None,
    cancel: threading.Event | None = None,
    timeout: float | None = None,
    inline: bool = False,
) -> JobResult:
    """Convert `source` to `target_format`, saving into `dest_dir`.

    `inline=True` runs in the calling thread (used by tests)."""
    cancel = cancel or threading.Event()
    source = Path(source)
    if not source.is_file():
        return JobResult("failed", error="The file no longer exists or can't be opened.")
    src_fmt = detect(source)
    if src_fmt is None:
        return JobResult("failed", error="This type of file is not supported.")
    conv = registry.find(src_fmt, target_format)
    if conv is None:
        return JobResult(
            "failed",
            error=f"{FORMATS[src_fmt].label} can't be converted to {FORMATS[target_format].label}.",
        )
    opts = {o.key: o.coerce((options or {}).get(o.key, o.default))
            for o in conv.options(src_fmt, target_format)}

    dest_dir = Path(dest_dir)
    try:
        dest_dir.mkdir(parents=True, exist_ok=True)
        work_dir = Path(tempfile.mkdtemp(prefix=".frmt-cnvrtr-", dir=dest_dir))
    except OSError:
        return JobResult(
            "failed", error=f"Can't save into “{dest_dir}”. Choose another folder you can write to."
        )

    req = Request(source, src_fmt, target_format, work_dir, safe_stem(source.stem), opts)
    try:
        if inline:
            result = _run_inline(req, on_progress, cancel)
        else:
            result = _run_in_process(req, on_progress, cancel, timeout or default_timeout(source))
        if result.status == "ok":
            result.outputs = _move_into_place(result.outputs, dest_dir)
        return result
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _run_inline(req, on_progress, cancel) -> JobResult:
    ctx = Context(req, on_progress=on_progress, is_cancelled=cancel.is_set)
    try:
        _execute(req, ctx)
    except Cancelled:
        return JobResult("cancelled")
    except ConversionError as exc:
        return JobResult("failed", error=str(exc))
    except Exception as exc:  # noqa: BLE001
        return JobResult("failed", error=_friendly_unexpected(exc), details=traceback.format_exc())
    return JobResult("ok", [p for p in ctx.outputs if p.exists()], ctx.warnings)


def _run_in_process(req, on_progress, cancel, timeout) -> JobResult:
    mpctx = mp.get_context("spawn")
    q = mpctx.Queue()
    proc = mpctx.Process(target=_child_main, args=(req, q), daemon=True)
    proc.start()
    started = time.monotonic()
    try:
        while True:
            if cancel.is_set():
                return JobResult("cancelled")
            if time.monotonic() - started > timeout:
                return JobResult(
                    "failed",
                    error=f"The conversion took longer than {int(timeout // 60)} minutes and was stopped.",
                )
            try:
                msg = q.get(timeout=0.1)
            except queue_mod.Empty:
                if not proc.is_alive():
                    # Give a just-finished process a moment to flush its last message.
                    try:
                        msg = q.get(timeout=0.5)
                    except queue_mod.Empty:
                        return JobResult(
                            "failed",
                            error="The converter stopped unexpectedly. The file may be damaged.",
                        )
                else:
                    continue
            kind = msg[0]
            if kind == "progress" and on_progress:
                on_progress(msg[1], msg[2])
            elif kind == "done":
                return JobResult("ok", [Path(p) for p in msg[1]], list(msg[2]))
            elif kind == "error":
                return JobResult("failed", error=msg[1], details=msg[2])
    finally:
        if proc.is_alive():
            proc.terminate()
        proc.join(timeout=5)
        if proc.is_alive():
            proc.kill()
            proc.join(timeout=5)
        q.close()


def _move_into_place(files: list[Path], dest_dir: Path) -> list[Path]:
    final: list[Path] = []
    taken: set[Path] = set()
    for f in files:
        target = unique_path(dest_dir / f.name, taken)
        taken.add(target)
        os.replace(f, target)
        final.append(target)
    return final
