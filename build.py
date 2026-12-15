#!/usr/bin/env python3
"""Erzeugt prompt_kurz.md und mbz-check-skill.zip. Aufruf: python3 build.py [--check]"""

from __future__ import annotations

import argparse
import io
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from mbzcheck.backup import Backup
from mbzcheck.rules import RULES, RULES_VERSION
from mbzcheck.whitelist import Whitelist

ROOT = Path(__file__).resolve().parent
SKILL_NAME = "mbz-check"
SKILL_FILES = ("validate_mbz.py", "pack_mbz.py", "whitelist.json", "template.mbz")
SEVERITY = {"error": "Fehler", "warning": "Warnung"}
# A fixed timestamp keeps the zip byte-identical between builds, so the test can detect outdated files.
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
# Internal plugins teachers never choose: the question bank storage module and the placeholder for broken questions.
INTERNAL = {"mod": {"qbank"}, "qtype": {"missingtype"}}


def plugin_list(whitelist: Whitelist, ptype: str) -> str:
    hidden = INTERNAL.get(ptype, set())
    names = sorted(n for n, p in whitelist.data["plugins"][ptype].items() if p["enabled"] and n not in hidden)
    return ", ".join(f"`{name}`" for name in names)


def rules_markdown() -> str:
    lines: list[str] = []
    group = None
    for rule in RULES.values():
        if rule.group != group:
            group = rule.group
            lines += ["", f"### {group}", ""]
        lines.append(f"- **{rule.id}** ({SEVERITY[rule.severity]}): {rule.title} → {rule.fix}")
    return "\n".join(lines).strip()


def shape(element: ET.Element) -> str:
    """Element name with the distinct shapes of its children, e.g. board(name, columns(column(name)))."""
    children: list[str] = []
    for child in element:
        child_shape = shape(child)
        if child_shape not in children:
            children.append(child_shape)
    return f"{element.tag}({', '.join(children)})" if children else element.tag


def skeletons(whitelist: Whitelist, backup: Backup) -> str:
    lines = []
    for act in sorted(backup.activities(), key=lambda a: a.modulename):
        plugin = whitelist.data["plugins"]["mod"].get(act.modulename)
        instance = backup.instance(act)
        if plugin and not plugin["standard"] and instance is not None:
            lines.append(f"- `{act.modulename}`: `{shape(instance)}`")
    return "\n".join(lines)


def values() -> dict[str, str]:
    whitelist = Whitelist.load(ROOT / "whitelist.json")
    backup = Backup.from_path(ROOT / "template.mbz")
    return {
        "PLATFORM": "Moodle " + ".".join(whitelist.release.split(".")[:2]),
        "RULES_VERSION": RULES_VERSION,
        "GENERATED": whitelist.generated[:10],
        "MODULES": plugin_list(whitelist, "mod"),
        "FORMATS": plugin_list(whitelist, "format"),
        "QTYPES": plugin_list(whitelist, "qtype"),
        "RULES": rules_markdown(),
        "SKELETONS": skeletons(whitelist, backup),
    }


def render(template: Path) -> str:
    text = template.read_text(encoding="utf-8")
    for key, value in values().items():
        text = text.replace("{{" + key + "}}", value)
    if "{{" in text:
        raise ValueError(f"Unbekannter Platzhalter in {template.name}.")
    return text


def render_prompt() -> str:
    return render(ROOT / "prompt" / "prompt_kurz.template.md")


def render_skill() -> str:
    return render(ROOT / "skill" / "SKILL.template.md")


def skill_files() -> dict[str, bytes]:
    files = {"SKILL.md": render_skill().encode("utf-8")}
    for name in SKILL_FILES:
        files[name] = (ROOT / name).read_bytes()
    for path in sorted((ROOT / "mbzcheck").rglob("*.py")):
        files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    return files


def skill_zip_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        for name, content in sorted(skill_files().items()):
            info = zipfile.ZipInfo(f"{SKILL_NAME}/{name}", date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zipped.writestr(info, content)
    return buffer.getvalue()


OUTPUTS = {
    "prompt_kurz.md": lambda: render_prompt().encode("utf-8"),
    "mbz-check-skill.zip": skill_zip_bytes,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Erzeugt prompt_kurz.md und mbz-check-skill.zip.")
    parser.add_argument("--check", action="store_true", help="Nur prüfen, ob die Dateien aktuell sind.")
    args = parser.parse_args(argv)
    outdated = []
    for name, output in OUTPUTS.items():
        content = output()
        path = ROOT / name
        if path.exists() and path.read_bytes() == content:
            continue
        if args.check:
            outdated.append(name)
        else:
            path.write_bytes(content)
            print(f"{name} geschrieben.")
    if outdated:
        print("Veraltet: " + ", ".join(outdated) + " – bitte python3 build.py ausführen.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
