"""Rules BDG-*: course badges and their activity-completion criteria."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Iterator

from ..backup import Backup, number, text
from ..findings import Finding
from ..registry import Context, check

CRITERIA_TYPE_ACTIVITY = "1"


def iter_badges(backup: Backup) -> list[ET.Element]:
    root = backup.xml("badges.xml")
    return [] if root is None else root.findall("badge")


def badge_label(badge: ET.Element) -> str:
    return f"Badge „{text(badge, 'name')}“"


def activity_targets(badge: ET.Element) -> Iterator[str]:
    for criterion in badge.iterfind("criteria/criterion"):
        if text(criterion, "criteriatype") != CRITERIA_TYPE_ACTIVITY:
            continue
        for parameter in criterion.iterfind("parameters/parameter"):
            if (text(parameter, "name") or "").startswith("module_"):
                yield text(parameter, "value") or ""


@check("BDG-01")
def targets_exist(ctx: Context) -> Iterator[Finding]:
    cmids = {a.moduleid for a in ctx.backup.activities()}
    for badge in iter_badges(ctx.backup):
        for cmid in activity_targets(badge):
            if cmid not in cmids:
                yield Finding("BDG-01", badge_label(badge), f"Die Aktivität mit der ID {cmid} ist nicht in der Sicherung.")


@check("BDG-02")
def targets_track_completion(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    activities = {a.moduleid: a for a in b.activities()}
    for badge in iter_badges(b):
        for cmid in activity_targets(badge):
            act = activities.get(cmid)
            if act is None:
                continue
            module = b.module(act)
            if text(module, "completion") in (None, "0"):
                yield Finding("BDG-02", badge_label(badge), f"{act.label} hat keine Abschlussverfolgung.")
            elif text(module, "completionpassgrade") == "1" and number(b.main_grade_item(act), "gradepass") <= 0:
                yield Finding("BDG-02", badge_label(badge), f"{act.label} verlangt Bestehen, hat aber keine Bestehensgrenze.")


@check("BDG-03")
def inactive_after_restore(ctx: Context) -> Iterator[Finding]:
    badges = iter_badges(ctx.backup)
    if badges:
        yield Finding("BDG-03", "badges.xml", f"{len(badges)} Badge(s) – nach dem Wiederherstellen alle deaktiviert.")


@check("BDG-04")
def supported_criteria(ctx: Context) -> Iterator[Finding]:
    badges = iter_badges(ctx.backup)
    if badges and not ctx.whitelist.course_badges_enabled:
        yield Finding("BDG-04", "badges.xml", "Kurs-Badges sind in mebis ausgeschaltet.")
    for badge in badges:
        for criterion in badge.iterfind("criteria/criterion"):
            ctype = text(criterion, "criteriatype") or ""
            if ctype.isdigit() and int(ctype) not in ctx.whitelist.course_badge_criteria:
                yield Finding("BDG-04", badge_label(badge), f"Kriterientyp {ctype} ist für Kurs-Badges nicht verfügbar.")
