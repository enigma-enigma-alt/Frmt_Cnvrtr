import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("release_tools", ROOT / "tools" / "release_tools.py")
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)

CHANGELOG = """# Changelog

## [Unreleased]
- work in progress

## [1.1.0] - 2027-02-01
### Fixed
- Faster PDFs → Word.

## [1.0.0] - 2027-01-01
- First release.
"""


def test_tag_must_match_app_version():
    from frmt_cnvrtr import __version__

    assert rt.check_version(f"v{__version__}") == 0
    assert rt.check_version(f"refs/tags/v{__version__}") == 0
    assert rt.check_version("v999.0.0") == 1


def test_changelog_section_is_found():
    assert rt.changelog_section("1.1.0", CHANGELOG) == "### Fixed\n- Faster PDFs → Word."
    assert rt.changelog_section("1.0.0", CHANGELOG) == "- First release."
    assert rt.changelog_section("2.0.0", CHANGELOG) == ""


def test_notes_file_is_utf8(tmp_path):
    out = tmp_path / "notes.md"
    assert rt.main(["x", "notes", "v9.9.9", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "FrmtCnvrtr-9.9.9-setup.exe" in text and "More info → Run anyway" in text
