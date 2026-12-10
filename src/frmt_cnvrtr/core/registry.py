"""The converter "plugin" system.

Each converter declares which source formats it reads, which target formats it
writes, how good the result is, and which options apply. The window builds its
"Convert to" list from this registry, so adding a format later only means adding
a converter module and listing it in `frmt_cnvrtr.converters.BUILTIN`.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from frmt_cnvrtr.core.formats import FORMATS

QUALITY_ORDER = {"high": 4, "good": 3, "medium": 2, "basic": 1}


class ConversionError(Exception):
    """A failure with a message that is safe and friendly to show to the user."""


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    kind: str  # "int", "choice", "bool", "text"
    default: Any
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[tuple[str, str], ...] = ()  # (value, label)
    help: str = ""
    suffix: str = ""

    def coerce(self, value: Any) -> Any:
        """Turn a stored/typed value into a valid one; fall back to default."""
        try:
            if self.kind == "int":
                v = int(value)
                if self.minimum is not None:
                    v = max(self.minimum, v)
                if self.maximum is not None:
                    v = min(self.maximum, v)
                return v
            if self.kind == "bool":
                return bool(value)
            if self.kind == "choice":
                return value if value in {c[0] for c in self.choices} else self.default
            return str(value)
        except (TypeError, ValueError):
            return self.default


@dataclass
class Request:
    source: Path
    source_format: str
    target_format: str
    work_dir: Path  # private temporary folder; outputs are moved into place afterwards
    stem: str
    options: dict[str, Any] = field(default_factory=dict)


class Context:
    """Lets a converter report progress/warnings and notice cancellation."""

    def __init__(
        self,
        request: Request,
        on_progress: Callable[[float, str], None] | None = None,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> None:
        self.request = request
        self.warnings: list[str] = []
        self.outputs: list[Path] = []
        self._on_progress = on_progress
        self._is_cancelled = is_cancelled

    def progress(self, fraction: float, message: str = "") -> None:
        self.check_cancel()
        if self._on_progress:
            self._on_progress(max(0.0, min(1.0, fraction)), message)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)

    def check_cancel(self) -> None:
        if self._is_cancelled and self._is_cancelled():
            raise Cancelled()

    def output_path(self, suffix: str = "", fmt: str | None = None) -> Path:
        """Path in the work folder for an output file, e.g. 'photo (page 2).png'."""
        ext = FORMATS[fmt or self.request.target_format].ext
        path = self.request.work_dir / f"{self.request.stem}{suffix}{ext}"
        self.outputs.append(path)
        return path


class Converter:
    """Base class for converters. Subclasses set the class attributes and
    implement `convert`."""

    id: str = ""
    sources: frozenset[str] = frozenset()
    targets: frozenset[str] = frozenset()
    priority: int = 0  # higher wins when two converters handle the same pair

    def handles(self, source: str, target: str) -> bool:
        return source in self.sources and target in self.targets and source != target

    def quality(self, source: str, target: str) -> str:
        return "good"

    def note(self, source: str, target: str) -> str:
        """Short limitation shown next to the target in the UI (may be empty)."""
        return ""

    def options(self, source: str, target: str) -> list[Option]:
        return []

    def convert(self, req: Request, ctx: Context) -> None:
        raise NotImplementedError


_registry: list[Converter] = []
_loaded = False


def register(conv: Converter | type[Converter]) -> Converter | type[Converter]:
    """Register a converter instance or class (usable as a class decorator)."""
    instance = conv() if isinstance(conv, type) else conv
    _registry.append(instance)
    return conv


def load_builtin() -> None:
    global _loaded
    if _loaded:
        return
    from frmt_cnvrtr.converters import BUILTIN

    for name in BUILTIN:
        importlib.import_module(f"frmt_cnvrtr.converters.{name}")
    _loaded = True


def find(source: str, target: str) -> Converter | None:
    load_builtin()
    matches = [c for c in _registry if c.handles(source, target)]
    return max(matches, key=lambda c: c.priority) if matches else None


@dataclass(frozen=True)
class Target:
    format: str
    quality: str
    note: str


def targets_for(source: str) -> list[Target]:
    """All formats a given source can become, best quality first."""
    load_builtin()
    result: dict[str, Target] = {}
    for fmt in FORMATS:
        conv = find(source, fmt)
        if conv:
            result[fmt] = Target(fmt, conv.quality(source, fmt), conv.note(source, fmt))
    return sorted(
        result.values(), key=lambda t: (-QUALITY_ORDER.get(t.quality, 0), list(FORMATS).index(t.format))
    )


def common_targets(sources: list[str]) -> list[Target]:
    """Targets valid for every given source (used when several files are added).
    The quality shown is the worst across the sources."""
    if not sources:
        return []
    per = [{t.format: t for t in targets_for(s)} for s in set(sources)]
    shared = set.intersection(*(set(p) for p in per))
    out = []
    for fmt in shared:
        worst = min((p[fmt] for p in per), key=lambda t: QUALITY_ORDER.get(t.quality, 0))
        out.append(worst)
    return sorted(out, key=lambda t: (-QUALITY_ORDER.get(t.quality, 0), list(FORMATS).index(t.format)))


def all_converters() -> list[Converter]:
    load_builtin()
    return list(_registry)
