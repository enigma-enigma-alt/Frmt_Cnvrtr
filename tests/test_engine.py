import threading

import pytest

from fixtures.samples import make_image
from frmt_cnvrtr.core import registry
from frmt_cnvrtr.core.formats import IMAGE_FORMATS, detect
from frmt_cnvrtr.core.naming import parse_page_range, safe_stem, unique_path
from frmt_cnvrtr.core.runner import run_job


def test_detect():
    assert detect("a/b/Photo.JPG") == "jpeg"
    assert detect("x.tif") == "tiff"
    assert detect("noext") is None


def test_targets_for_images_and_pdf():
    png = {t.format for t in registry.targets_for("png")}
    assert png == (set(IMAGE_FORMATS) - {"png"}) | {"pdf"}
    pdf = {t.format for t in registry.targets_for("pdf")}
    assert set(IMAGE_FORMATS) <= pdf


def test_common_targets():
    common = {t.format for t in registry.common_targets(["png", "jpeg"])}
    assert "pdf" in common and "webp" in common
    assert "png" not in common and "jpeg" not in common  # each excludes its own format


def test_unique_path(tmp_path):
    p = tmp_path / "a.png"
    assert unique_path(p) == p
    p.write_bytes(b"x")
    assert unique_path(p).name == "a (1).png"
    (tmp_path / "a (1).png").write_bytes(b"x")
    assert unique_path(p).name == "a (2).png"


def test_safe_stem():
    assert safe_stem('bad:na*me?') == "bad_na_me_"
    assert safe_stem("CON") == "_CON"
    assert safe_stem("  ünï  côdé ") == "  ünï  côdé"


@pytest.mark.parametrize("text,count,expected", [
    ("", 3, [0, 1, 2]),
    ("2", 3, [1]),
    ("1-2, 3", 5, [0, 1, 2]),
    ("4-", 6, [3, 4, 5]),
    ("2-99", 3, [1, 2]),
])
def test_page_range(text, count, expected):
    assert parse_page_range(text, count) == expected


@pytest.mark.parametrize("text", ["abc", "0", "5-2", "9"])
def test_page_range_errors(text):
    with pytest.raises(ValueError):
        parse_page_range(text, 3)


def test_never_overwrites_existing_output(tmp_path):
    src = make_image(tmp_path / "pic.png")
    (tmp_path / "pic.jpg").write_bytes(b"existing")
    r = run_job(src, "jpeg", tmp_path, inline=True)
    assert r.status == "ok"
    assert r.outputs[0].name == "pic (1).jpg"
    assert (tmp_path / "pic.jpg").read_bytes() == b"existing"


def test_unsupported_pair(tmp_path):
    src = make_image(tmp_path / "pic.png")
    r = run_job(src, "xlsx", tmp_path, inline=True)
    assert r.status == "failed" and "can't be converted" in r.error


def test_missing_file(tmp_path):
    r = run_job(tmp_path / "gone.png", "jpeg", tmp_path, inline=True)
    assert r.status == "failed"


def _leftover_temp_dirs(folder):
    return [p for p in folder.iterdir() if p.name.startswith(".frmt-cnvrtr-")]


def test_runs_in_separate_process(tmp_path):
    src = make_image(tmp_path / "in process ü.png")
    seen = []
    r = run_job(src, "webp", tmp_path / "out", on_progress=lambda f, m: seen.append(f))
    assert r.status == "ok", r.error
    assert r.outputs[0].exists() and r.outputs[0].suffix == ".webp"
    assert seen and seen[-1] == 1.0
    assert not _leftover_temp_dirs(tmp_path / "out")


def test_cancel_leaves_nothing_behind(tmp_path):
    src = make_image(tmp_path / "pic.png")
    cancel = threading.Event()
    cancel.set()
    r = run_job(src, "jpeg", tmp_path, cancel=cancel)
    assert r.status == "cancelled"
    assert not (tmp_path / "pic.jpg").exists()
    assert not _leftover_temp_dirs(tmp_path)


def test_damaged_file_fails_friendly(tmp_path):
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\n" + b"garbage" * 50)
    r = run_job(bad, "jpeg", tmp_path)
    assert r.status == "failed"
    assert "could not be read" in r.error
    assert not _leftover_temp_dirs(tmp_path)


def test_cancel_mid_conversion_stops_quickly(tmp_path):
    import time

    from fixtures.samples import make_pdf

    src = make_pdf(tmp_path / "long.pdf", pages=40)
    cancel = threading.Event()
    started = []
    timer = threading.Timer(1.5, cancel.set)
    timer.start()
    t0 = time.monotonic()
    r = run_job(src, "png", tmp_path / "out", {"dpi": 600}, cancel=cancel,
                on_progress=lambda f, m: started.append(f))
    elapsed = time.monotonic() - t0
    assert r.status == "cancelled"
    assert started, "conversion should have begun before cancelling"
    assert elapsed < 6
    assert not list((tmp_path / "out").glob("*.png"))
    assert not _leftover_temp_dirs(tmp_path / "out")
