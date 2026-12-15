"""Runs every registered check against a backup."""

from __future__ import annotations

import time

from . import checks as _checks  # noqa: F401  Importing registers all checks.
from . import registry
from .backup import MAIN, Backup
from .findings import Finding
from .whitelist import Whitelist


def validate(backup: Backup, whitelist: Whitelist, now: int | None = None) -> list[Finding]:
    if not backup.has(MAIN):
        return [Finding("STR-01", MAIN, "moodle_backup.xml fehlt im Archiv.")]
    ctx = registry.Context(backup, whitelist, int(time.time()) if now is None else now)
    findings: list[Finding] = []
    for rule_id, fn in registry.REGISTRY:
        try:
            findings.extend(fn(ctx))
        except Exception as error:  # A broken backup must never crash the report.
            findings.append(Finding(rule_id, "-", f"Konnte nicht geprüft werden ({type(error).__name__}: {error}).",
                                    "error"))
    return findings
