"""Small helpers used by the GitHub release workflow.

  python tools/release_tools.py check-version v1.2.0   # the tag must match the app's version
  python tools/release_tools.py notes v1.2.0 OUT.md    # writes that version's release notes
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT = ROOT / "src" / "frmt_cnvrtr" / "__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"
REPO_URL = "https://github.com/enigma-enigma-alt/Frmt_Cnvrtr"


def app_version() -> str:
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', INIT.read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit("Couldn't find __version__ in src/frmt_cnvrtr/__init__.py")
    return m.group(1)


def tag_to_version(tag: str) -> str:
    return tag.strip().removeprefix("refs/tags/").lstrip("vV")


def check_version(tag: str) -> int:
    version, wanted = app_version(), tag_to_version(tag)
    if version != wanted:
        print(f"The tag '{tag}' says version {wanted}, but the app says {version} "
              f"(src/frmt_cnvrtr/__init__.py). Change one so they match, then tag again.")
        return 1
    print(f"Tag and app version agree: {version}")
    return 0


def changelog_section(version: str, text: str | None = None) -> str:
    text = CHANGELOG.read_text(encoding="utf-8") if text is None else text
    m = re.search(rf"^## \[?v?{re.escape(version)}\]?[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def notes(tag: str) -> str:
    version = tag_to_version(tag)
    section = changelog_section(version) or f"See [CHANGELOG.md]({REPO_URL}/blob/main/CHANGELOG.md)."
    return f"""{section}

## Download

- **FrmtCnvrtr-{version}-setup.exe** – the installer (recommended). No administrator rights needed.
- **FrmtCnvrtr-{version}-portable.zip** – no installation: unzip and run `FrmtCnvrtr.exe`.
- **SHA256SUMS.txt** – checksums to confirm the downloads are intact.

If Windows shows "Windows protected your PC", click **More info → Run anyway**
(the installer isn't code-signed yet).
"""


def main(argv: list[str]) -> int:
    if argv[1:2] == ["check-version"] and len(argv) == 3:
        return check_version(argv[2])
    if argv[1:2] == ["notes"] and len(argv) == 4:
        out = Path(argv[3])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(notes(argv[2]), encoding="utf-8")
        print(f"Wrote release notes to {out}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
