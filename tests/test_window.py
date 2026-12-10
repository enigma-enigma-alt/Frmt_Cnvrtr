from frmt_cnvrtr.settings import Settings, load_settings
from frmt_cnvrtr.ui import theme
from frmt_cnvrtr.ui.main_window import MainWindow


def test_window_builds_and_accepts_files(qapp, tmp_path):
    f = tmp_path / "my file ü.txt"
    f.write_text("hi", encoding="utf-8")
    w = MainWindow(Settings())
    w.add_files([f, tmp_path, tmp_path / "missing.png"])
    assert w.files == [f]
    assert "my file ü.txt" in w.file_label.text()
    w.close()


def test_theme_toggle_is_remembered(qapp):
    w = MainWindow(Settings())
    w.set_theme("dark")
    assert load_settings().theme == "dark"
    assert qapp.palette().window().color().lightness() < 100
    w.set_theme("light")
    assert qapp.palette().window().color().lightness() > 200
    w.close()


def test_resolve_theme():
    assert theme.resolve("dark") == "dark"
    assert theme.resolve("light") == "light"
    assert theme.resolve("system") in ("light", "dark")


def _wait_until_idle(qapp, w, timeout=30):
    import time

    end = time.monotonic() + timeout
    while w.worker is not None and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.02)
    assert w.worker is None, "conversion did not finish in time"


def test_targets_offered_match_files(qapp, tmp_path):
    from fixtures.samples import make_image, make_pdf

    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([make_image(tmp_path / "a.png")])
    offered = [w.format_combo.itemData(i) for i in range(w.format_combo.count())]
    assert "png" not in offered and {"jpeg", "webp", "pdf"} <= set(offered)
    w.add_files([make_pdf(tmp_path / "b.pdf")])
    offered = {w.format_combo.itemData(i) for i in range(w.format_combo.count())}
    assert "pdf" not in offered and "png" not in offered and "jpeg" in offered
    w.close()


def test_convert_end_to_end_in_window(qapp, tmp_path):
    from fixtures.samples import make_image

    srcs = [make_image(tmp_path / f"photo {i}.png") for i in range(3)]
    w = MainWindow(Settings())
    w.interactive = False
    w.add_files(srcs)
    w.format_combo.setCurrentIndex(w.format_combo.findData("jpeg"))
    w.convert()
    assert w.cancel_btn.isVisibleTo(w) and not w.convert_btn.isEnabled()
    _wait_until_idle(qapp, w)
    for i in range(3):
        assert (tmp_path / f"photo {i}.jpg").exists()
    assert "Done" in w.last_summary
    assert w.convert_btn.isEnabled()
    w.close()


def test_failure_is_reported(qapp, tmp_path):
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"not an image")
    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([bad])
    w.format_combo.setCurrentIndex(w.format_combo.findData("jpeg"))
    w.convert()
    _wait_until_idle(qapp, w)
    assert "broken.png" in w.last_summary and "could not be read" in w.last_summary
    w.close()
