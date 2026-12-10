import importlib.util
from pathlib import Path

from frmt_cnvrtr.core.formats import all_extensions

ROOT = Path(__file__).resolve().parent.parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "packaging" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_right_click_entries_cover_every_supported_extension():
    text = _load("prepare_build").registry_entries()
    for ext in all_extensions():
        assert f"SystemFileAssociations\\{ext}\\shell\\FrmtCnvrtr" in text
    assert text.count("uninsdeletekey") == 4 * len(all_extensions())  # removed on uninstall
    assert "Root: HKA" in text and "HKLM" not in text  # per-user unless installing for all users
    assert "Convert with Frmt Cnvrtr…" in text


def test_version_info_is_numeric():
    module = _load("prepare_build")
    assert module.version_tuple("1.2.3") == (1, 2, 3, 0)
    assert module.version_tuple("1.0.0rc1") == (1, 0, 0, 0)
    assert "FileVersion" in module.version_info()


def test_every_bundled_library_is_in_the_notices():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8").lower()
    reqs = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    names = [r.split("==")[0].strip().lower() for r in reqs if r.strip() and not r.startswith("#")]
    aliases = {"pyside6-essentials": "pyside6", "beautifulsoup4": "beautiful soup"}
    missing = [n for n in names if aliases.get(n, n).replace("_", "-") not in notices.replace("_", "-")]
    assert not missing, f"add these to THIRD_PARTY_NOTICES.md: {missing}"
