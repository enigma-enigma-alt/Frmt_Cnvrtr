"""Runs a list of conversions on a background thread and reports back to the window.

Each individual conversion itself runs in a separate process (see core.runner),
so this thread only waits and relays progress.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from frmt_cnvrtr.core.runner import JobResult, run_job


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

    def __init__(self, jobs: list[Job], inline: bool = False) -> None:
        super().__init__()
        self.jobs = jobs
        self.inline = inline
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self) -> None:
        for i, job in enumerate(self.jobs):
            if self._cancel.is_set():
                self.job_finished.emit(i, JobResult("cancelled"))
                continue
            self.job_started.emit(i)
            try:
                result = run_job(
                    job.source, job.target_format, job.dest_dir, job.options,
                    on_progress=lambda f, m, i=i: self.progress.emit(i, f, m),
                    cancel=self._cancel, inline=self.inline,
                )
            except Exception as exc:  # noqa: BLE001 - never let the thread die silently
                result = JobResult("failed", error=f"Unexpected problem: {exc}")
            self.job_finished.emit(i, result)
        self.all_finished.emit(self._cancel.is_set())


def start_worker(worker: ConvertWorker) -> QThread:
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.all_finished.connect(thread.quit)
    thread.start()
    return thread
