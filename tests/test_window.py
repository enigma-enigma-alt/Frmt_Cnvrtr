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
