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


# ---- milestone (e): batch list and options ---------------------------------------

def test_queue_appears_for_several_files(qapp, tmp_path):
    from fixtures.samples import make_image

    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([make_image(tmp_path / "one.png")])
    assert not w.queue.isVisibleTo(w) and w.convert_btn.text() == "Convert"
    w.add_files([make_image(tmp_path / "two.png"), make_image(tmp_path / "three.png")])
    assert w.queue.isVisibleTo(w) and w.queue.topLevelItemCount() == 3
    assert w.convert_btn.text() == "Convert All"
    w.remove_rows([0])
    assert [p.name for p in w.files] == ["two.png", "three.png"]
    w.close()


def test_dropping_a_folder_adds_its_supported_files(qapp, tmp_path):
    from fixtures.samples import make_image

    folder = tmp_path / "photos"
    folder.mkdir()
    make_image(folder / "a.png")
    make_image(folder / "b.jpg")
    (folder / "notes.xyz").write_text("x")
    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([folder])
    assert sorted(p.name for p in w.files) == ["a.png", "b.jpg"]
    w.close()


def test_options_panel_shows_relevant_options(qapp, tmp_path):
    from fixtures.samples import make_image, make_pdf

    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([make_image(tmp_path / "a.png")])
    w.format_combo.setCurrentIndex(w.format_combo.findData("jpeg"))
    assert set(w.options_panel.values()) == {"quality", "resize_percent", "max_side"}
    w.format_combo.setCurrentIndex(w.format_combo.findData("bmp"))
    assert "quality" not in w.options_panel.values()
    w.clear_files()
    w.add_files([make_pdf(tmp_path / "d.pdf")])
    w.format_combo.setCurrentIndex(w.format_combo.findData("png"))
    assert set(w.options_panel.values()) == {"dpi", "pages"}
    assert w.options_panel.values()["dpi"] == 150
    w.close()


def test_batch_with_options_statuses_and_memory(qapp, tmp_path):
    from PIL import Image

    srcs = []
    for i in range(4):
        p = tmp_path / f"noise {i}.png"
        Image.effect_noise((200, 200), 60).convert("RGB").save(p)
        srcs.append(p)
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"not an image")
    w = MainWindow(Settings())
    w.interactive = False
    w.add_files([*srcs, bad])
    w.format_combo.setCurrentIndex(w.format_combo.findData("jpeg"))
    w.options_panel.widget("quality").setValue(15)
    w.options_panel.widget("resize_percent").setValue(50)
    w.convert()
    _wait_until_idle(qapp, w, timeout=60)
    for i in range(4):
        with Image.open(tmp_path / f"noise {i}.jpg") as im:
            assert im.size == (100, 100)
        assert "Done" in w.queue.state_text(i)
    assert "Failed" in w.queue.state_text(4)
    assert "broken.png" in w.last_summary and "4 of 5" in w.last_summary
    # the chosen quality is remembered for next time
    w2 = MainWindow(w.settings)
    w2.add_files([srcs[0]])
    w2.format_combo.setCurrentIndex(w2.format_combo.findData("jpeg"))
    assert w2.options_panel.values()["quality"] == 15
    w2.options_panel.reset()
    assert w2.options_panel.values()["quality"] == 90
    w.close()
    w2.close()


def test_cancel_batch_from_window(qapp, tmp_path):
    from fixtures.samples import make_pdf

    srcs = [make_pdf(tmp_path / f"long {i}.pdf", pages=30) for i in range(4)]
    w = MainWindow(Settings())
    w.interactive = False
    w.add_files(srcs)
    w.format_combo.setCurrentIndex(w.format_combo.findData("png"))
    w.options_panel.widget("dpi").setValue(600)
    w.convert()
    import time

    t0 = time.monotonic()
    while time.monotonic() - t0 < 1.5:
        qapp.processEvents()
        time.sleep(0.02)
    w.cancel()
    _wait_until_idle(qapp, w, timeout=15)
    states = [w.queue.state_text(i) for i in range(4)]
    assert any("Cancelled" in s for s in states)
    assert "cancelled" in w.last_summary
    assert not list(tmp_path.glob(".frmt-cnvrtr-*"))
    w.close()
