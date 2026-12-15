"""Rules ASG-*: assignments and AI Feedback (assignfeedback_aif).

Students see feedback only if the grade is visible (no grade type or a non-hidden gradebook grade)
and, with marking workflow, only in state "released". AI Feedback rebuilds its runtime config from
assign_plugin_config (prompt, autogenerate, …) and only reads online text and file submissions.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Iterator

from ..backup import Activity, number, text
from ..findings import Finding
from ..registry import Context, check

AIF = ("assignfeedback", "aif")


def assign_config(instance: ET.Element) -> dict[tuple[str, str, str], str]:
    config = {}
    for pc in instance.iterfind("plugin_configs/plugin_config"):
        key = (text(pc, "subtype") or "", text(pc, "plugin") or "", text(pc, "name") or "")
        config[key] = text(pc, "value") or ""
    return config


def assignments(ctx: Context) -> Iterator[tuple[Activity, ET.Element, dict[tuple[str, str, str], str]]]:
    for act in ctx.backup.activities():
        if act.modulename != "assign":
            continue
        instance = ctx.backup.instance(act)
        if instance is not None:
            yield act, instance, assign_config(instance)


def enabled(config: dict, subtype: str, plugin: str) -> bool:
    return config.get((subtype, plugin, "enabled")) == "1"


@check("ASG-01")
def enabled_entries(ctx: Context) -> Iterator[Finding]:
    for act, _instance, config in assignments(ctx):
        used = {(s, p) for (s, p, _n) in config if s in ("assignsubmission", "assignfeedback")}
        for subtype, plugin in sorted(used):
            if (subtype, plugin, "enabled") not in config:
                yield Finding("ASG-01", act.label, f"{subtype}_{plugin} hat keinen Eintrag „enabled“.")


@check("ASG-02")
def grade_item_exists(ctx: Context) -> Iterator[Finding]:
    for act, instance, _config in assignments(ctx):
        if number(instance, "grade") != 0 and ctx.backup.main_grade_item(act) is None:
            yield Finding("ASG-02", act.label,
                          f"grade={text(instance, 'grade')}, aber grades.xml enthält keinen passenden grade_item.")


@check("ASG-03")
def grade_item_visible(ctx: Context) -> Iterator[Finding]:
    for act, _instance, _config in assignments(ctx):
        item = ctx.backup.main_grade_item(act)
        if item is not None and text(item, "hidden") not in (None, "0"):
            yield Finding("ASG-03", act.label, f"grade_item hidden={text(item, 'hidden')}.")


@check("ASG-04")
def aif_config_complete(ctx: Context) -> Iterator[Finding]:
    for act, _instance, config in assignments(ctx):
        if not enabled(config, *AIF):
            continue
        missing = []
        if not config.get((*AIF, "prompt"), "").strip():
            missing.append("prompt")
        if (*AIF, "autogenerate") not in config:
            missing.append("autogenerate")
        if missing:
            yield Finding("ASG-04", act.label, "Es fehlt: " + ", ".join(missing) + ".")


@check("ASG-05")
def aif_has_readable_submission(ctx: Context) -> Iterator[Finding]:
    for act, _instance, config in assignments(ctx):
        if enabled(config, *AIF) and not (enabled(config, "assignsubmission", "onlinetext")
                                          or enabled(config, "assignsubmission", "file")):
            yield Finding("ASG-05", act.label, "Weder onlinetext noch file ist aktiviert.")


@check("ASG-06")
def aif_marking_workflow(ctx: Context) -> Iterator[Finding]:
    for act, instance, config in assignments(ctx):
        if enabled(config, *AIF) and text(instance, "markingworkflow") == "1":
            yield Finding("ASG-06", act.label, "markingworkflow=1.")


@check("ASG-07")
def aif_submission_drafts(ctx: Context) -> Iterator[Finding]:
    for act, instance, config in assignments(ctx):
        if (enabled(config, *AIF) and config.get((*AIF, "autogenerate")) == "1"
                and text(instance, "submissiondrafts") == "1"):
            yield Finding("ASG-07", act.label, "autogenerate=1 und submissiondrafts=1.")


@check("ASG-08")
def aif_rubric(ctx: Context) -> Iterator[Finding]:
    for act, instance, config in assignments(ctx):
        if config.get((*AIF, "applyrubricgrades")) != "1":
            continue
        grading = ctx.backup.xml(f"{act.directory}/grading.xml")
        has_rubric = grading is not None and any(text(d, "method") == "rubric" for d in grading.iter("definition"))
        if text(instance, "markingworkflow") != "1" or not has_rubric:
            yield Finding("ASG-08", act.label,
                          f"markingworkflow={text(instance, 'markingworkflow')}, Rubrik vorhanden: {'ja' if has_rubric else 'nein'}.")


@check("ASG-09")
def dates(ctx: Context) -> Iterator[Finding]:
    for act, instance, _config in assignments(ctx):
        start, due, cutoff, grading = (int(number(instance, f)) for f in
                                       ("allowsubmissionsfromdate", "duedate", "cutoffdate", "gradingduedate"))
        problems = []
        if start and due and start > due:
            problems.append("Abgabebeginn liegt nach der Fälligkeit")
        if due and cutoff and due > cutoff:
            problems.append("letzte Abgabemöglichkeit liegt vor der Fälligkeit")
        if due and grading and grading < due:
            problems.append("Bewertungsfrist liegt vor der Fälligkeit")
        if any(0 < t < ctx.now for t in (due, cutoff)):
            problems.append("Fälligkeit oder letzte Abgabemöglichkeit liegt in der Vergangenheit")
        if problems:
            yield Finding("ASG-09", act.label, "; ".join(problems) + ".")
