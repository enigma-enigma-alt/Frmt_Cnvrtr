"""Runs a list of conversions in the background and reports back to the window.

Each conversion runs in its own process (see core.runner); this worker only
waits for them and relays progress. Several files are converted at the same
time on multi-core PCs.
"""

from __future__ import annotations

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from frmt_cnvrtr.core.runner import JobResult, run_job


def default_parallel() -> int:
    """Up to 3 conversions at once, leaving cores free so the PC stays responsive."""
    return max(1, min(3, (os.cpu_count() or 2) // 2))


@dataclass
class Job:
    source: Path
    target_format: str
    dest_dir: Path
    options: dict[str, Any] = field(default_factory=dict)


class ConvertWorker(QObject):
    progress = Signal(int, float, str)  # job index, fraction 0..1, message
    job_started = Signal(int)
    job_finished = Signal(int, object)  # job index, JobResult
    all_finished = Signal(bool)  # True if cancelled

    def __init__(self, jobs: list[Job], inline: bool = False, parallel: int | None = None) -> None:
        super().__init__()
        self.jobs = jobs
        self.inline = inline
        self.parallel = 1 if inline else (parallel or default_parallel())
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def _run_one(self, i: int) -> None:
        job = self.jobs[i]
        if self._cancel.is_set():
            self.job_finished.emit(i, JobResult("cancelled"))
            return
        self.job_started.emit(i)
        try:
            result = run_job(
                job.source, job.target_format, job.dest_dir, job.options,
                on_progress=lambda f, m, i=i: self.progress.emit(i, f, m),
                cancel=self._cancel, inline=self.inline,
            )
        except Exception as exc:  # noqa: BLE001 - never let a worker thread die silently
            result = JobResult("failed", error=f"Unexpected problem: {exc}")
        self.job_finished.emit(i, result)

    def run(self) -> None:
        if self.parallel == 1:
            for i in range(len(self.jobs)):
                self._run_one(i)
        else:
            with ThreadPoolExecutor(max_workers=self.parallel) as pool:
                list(pool.map(self._run_one, range(len(self.jobs))))
        self.all_finished.emit(self._cancel.is_set())


def start_worker(worker: ConvertWorker) -> QThread:
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.all_finished.connect(thread.quit)
    thread.start()
    return thread
