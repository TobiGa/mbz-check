"""Renders findings as a German report for teachers or as JSON for the Claude Skill."""

from __future__ import annotations

import json

from . import __version__
from .findings import Finding
from .rules import RULES, RULES_VERSION
from .whitelist import Whitelist

HEADINGS = {"error": "FEHLER", "warning": "WARNUNGEN"}


def sort_key(finding: Finding) -> tuple:
    return (0 if finding.severity == "error" else 1, finding.rule, finding.where)


def summary(errors: int, warnings: int) -> str:
    counted = f"{errors} Fehler, {warnings} Warnung{'' if warnings == 1 else 'en'}"
    if errors:
        return f"Ergebnis: {counted}. Bitte die Fehler beheben, bevor die Datei in mebis wiederhergestellt wird."
    if warnings:
        return f"Ergebnis: {counted}. Die Datei kann wiederhergestellt werden; bitte die Warnungen prüfen."
    return "Ergebnis: keine Fehler gefunden."


def to_text(findings: list[Finding], *, filename: str, whitelist: Whitelist) -> str:
    lines = [
        f"mbz-check {__version__} · Regeln v{RULES_VERSION} · mebis: Moodle {whitelist.release} "
        f"(Plugin-Liste vom {whitelist.generated[:10]})",
        f"Datei: {filename}",
        "",
    ]
    for severity in ("error", "warning"):
        group = sorted((f for f in findings if f.severity == severity), key=sort_key)
        if not group:
            continue
        lines.append(f"{HEADINGS[severity]} ({len(group)})")
        for finding in group:
            rule = RULES[finding.rule]
            lines.append(f"  [{finding.rule}] {rule.title} – {finding.where}")
            lines.append(f"      {finding.detail}")
            lines.append(f"      → {rule.fix}")
        lines.append("")
    errors = sum(1 for f in findings if f.severity == "error")
    lines.append(summary(errors, len(findings) - errors))
    return "\n".join(lines)


def to_json(findings: list[Finding], *, filename: str, whitelist: Whitelist) -> str:
    return json.dumps({
        "tool": __version__,
        "rules_version": RULES_VERSION,
        "platform": whitelist.release,
        "whitelist_generated": whitelist.generated,
        "file": filename,
        "findings": [
            {"rule": f.rule, "severity": f.severity, "title": RULES[f.rule].title, "where": f.where,
             "detail": f.detail, "fix": RULES[f.rule].fix}
            for f in sorted(findings, key=sort_key)
        ],
    }, ensure_ascii=False, indent=2)
