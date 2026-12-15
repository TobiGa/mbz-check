#!/usr/bin/env python3
"""Packt einen entpackten Kursordner als .mbz. Aufruf: python3 pack_mbz.py <ordner> <datei.mbz>"""

from __future__ import annotations

import sys
import tarfile
from pathlib import Path


def pack(folder: Path, target: Path) -> None:
    if not (folder / "moodle_backup.xml").is_file():
        raise SystemExit(f"Im Ordner {folder} fehlt moodle_backup.xml auf oberster Ebene.")
    with tarfile.open(target, "w:gz") as tar:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            tar.add(path, arcname=path.relative_to(folder).as_posix())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Aufruf: python3 pack_mbz.py <ordner> <datei.mbz>")
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"{sys.argv[2]} geschrieben.")
