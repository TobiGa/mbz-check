"""Command line: python3 validate_mbz.py <datei.mbz> [--json] [--whitelist PATH]."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .backup import ArchiveError, Backup
from .report import to_json, to_text
from .validator import validate
from .whitelist import Whitelist

DEFAULT_WHITELIST = Path(__file__).resolve().parent.parent / "whitelist.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="validate_mbz.py",
        description="Prüft eine Moodle-Kurssicherung (.mbz) auf Probleme in mebis.")
    parser.add_argument("mbz", help="Pfad zur .mbz-Datei")
    parser.add_argument("--json", action="store_true", help="Ergebnis als JSON ausgeben")
    parser.add_argument("--whitelist", default=str(DEFAULT_WHITELIST), help="Pfad zu whitelist.json")
    args = parser.parse_args(argv)
    whitelist = Whitelist.load(args.whitelist)
    try:
        backup = Backup.from_path(args.mbz)
    except (ArchiveError, OSError) as error:
        print(f"Die Datei ist nicht lesbar: {error}", file=sys.stderr)
        return 2
    findings = validate(backup, whitelist)
    render = to_json if args.json else to_text
    print(render(findings, filename=Path(args.mbz).name, whitelist=whitelist))
    return 1 if any(f.severity == "error" for f in findings) else 0
