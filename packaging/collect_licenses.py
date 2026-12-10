"""Copies every license text the app must ship into the packaged folder.

Result (inside dist/FrmtCnvrtr):
  LICENSE.txt, THIRD_PARTY_NOTICES.md
  licenses/<package>/...   license files of each bundled library
  licenses/Python/LICENSE.txt
  licenses/Qt/LGPL-3.0.txt, GPL-3.0.txt
"""

from __future__ import annotations

import re
import shutil
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LICENSE_NAME = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.I)


def requirement_names() -> list[str]:
    names = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            names.append(re.split(r"[=<>!~\[ ]", line, maxsplit=1)[0])
    return names + ["pyinstaller"]  # its start-up program is inside the exe


def copy_dist_licenses(name: str, target: Path) -> int:
    dist = metadata.distribution(name)
    count = 0
    for f in dist.files or []:
        parts = Path(str(f)).parts
        in_license_dir = any(p == "licenses" for p in parts) and ".dist-info" in str(f)
        if in_license_dir or (".dist-info" in str(f) and LICENSE_NAME.search(parts[-1])):
            src = Path(dist.locate_file(f))
            if not src.is_file():
                continue
            rel = Path(*parts[parts.index("licenses") + 1:]) if "licenses" in parts else Path(parts[-1])
            dest = target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            count += 1
    return count


def main(out: str) -> int:
    app_dir = Path(out)
    lic = app_dir / "licenses"
    shutil.rmtree(lic, ignore_errors=True)
    shutil.copyfile(ROOT / "LICENSE", app_dir / "LICENSE.txt")
    shutil.copyfile(ROOT / "THIRD_PARTY_NOTICES.md", app_dir / "THIRD_PARTY_NOTICES.md")
    extra = ROOT / "packaging" / "licenses-extra"  # for packages that don't ship their license
    missing = []
    for name in requirement_names():
        n = copy_dist_licenses(name, lic / name)
        if (extra / name).is_dir():
            shutil.copytree(extra / name, lic / name, dirs_exist_ok=True)
            n += 1
        if n == 0:
            missing.append(name)
    (lic / "Python").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", lic / "Python" / "LICENSE.txt")
    (lic / "Qt").mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "packaging" / "licenses").glob("*.txt"):
        shutil.copyfile(f, lic / "Qt" / f.name)
    print(f"Copied license files into {lic}")
    if missing:
        print("ERROR - no license file found for:", ", ".join(missing))
        print("Add one under packaging/licenses-extra/<package>/ before releasing.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
