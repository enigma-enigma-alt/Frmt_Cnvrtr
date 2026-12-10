"""Proves the *packaged* app converts files (run by build.ps1 after packaging).

Creates small sample files, asks FrmtCnvrtr.exe to convert each one using its hidden
--selftest-convert switch, and checks the results. Exits with 1 if anything fails.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]

from fixtures import samples  # noqa: E402

CASES = [
    ("png", "jpeg"), ("png", "pdf"), ("pdf", "png"), ("pdf", "docx"), ("pdf", "pptx"),
    ("md", "pdf"), ("md", "docx"), ("docx", "pdf"), ("docx", "md"), ("html", "pdf"),
    ("txt", "pdf"), ("xlsx", "csv"), ("xlsx", "pdf"), ("csv", "xlsx"), ("pptx", "pdf"), ("pptx", "md"),
]
MAKERS = {
    "png": lambda p: samples.make_image(p / "photo ü.png", alpha=True),
    "pdf": lambda p: samples.make_structured_pdf(p / "report ü.pdf"),
    "md": lambda p: samples.make_md(p / "notes ü.md"),
    "docx": lambda p: samples.make_docx(p / "letter ü.docx"),
    "html": lambda p: samples.make_html(p / "page" / "page ü.html"),
    "txt": lambda p: samples.make_txt(p / "plain ü.txt"),
    "xlsx": lambda p: samples.make_xlsx(p / "book ü.xlsx"),
    "csv": lambda p: samples.make_csv(p / "table ü.csv"),
    "pptx": lambda p: samples.make_pptx(p / "deck ü.pptx"),
}


def main(exe: str, work: str) -> int:
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    work_dir = Path(work)
    shutil.rmtree(work_dir, ignore_errors=True)
    (work_dir / "in" / "page").mkdir(parents=True)
    sources = {fmt: make(work_dir / "in") for fmt, make in MAKERS.items()}
    failures = 0
    for src_fmt, dst_fmt in CASES:
        out = work_dir / "out" / f"{src_fmt}-to-{dst_fmt}"
        result_file = work_dir / f"{src_fmt}-to-{dst_fmt}.json"
        t0 = time.monotonic()
        try:
            proc = subprocess.run([exe, "--selftest-convert", str(sources[src_fmt]), dst_fmt, str(out),
                                   str(result_file)], timeout=180, check=False)
        except subprocess.TimeoutExpired:
            # Usually means the packaged app showed an error box; see the .trace.txt file.
            proc = subprocess.CompletedProcess([], returncode=-1)
        took = time.monotonic() - t0
        try:
            result = json.loads(result_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = {"status": "no result", "error": f"exit code {proc.returncode}", "outputs": []}
        ok = result["status"] == "ok" and result["outputs"] and all(
            Path(p).is_file() and Path(p).stat().st_size > 0 for p in result["outputs"])
        mark = "OK  " if ok else "FAIL"
        print(f"  {mark} {src_fmt:>4} -> {dst_fmt:<4} {took:5.1f}s  {result.get('error', '')}")
        if not ok:
            failures += 1
            if result.get("details"):
                print(result["details"])
    print(f"Smoke test: {len(CASES) - failures} of {len(CASES)} conversions worked in the packaged app.")
    # Update check (needs internet, so it only informs and never fails the build).
    update_file = work_dir / "update.json"
    try:
        subprocess.run([exe, "--selftest-update", str(update_file)], timeout=60, check=False)
        update = json.loads(update_file.read_text(encoding="utf-8"))
        print(f"  Update check from the packaged app: {update['status']} {update.get('error', '')}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"  Update check from the packaged app could not run: {exc}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
