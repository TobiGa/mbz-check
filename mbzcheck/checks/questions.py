"""Rules QB-*: numerical answers, Cloze consistency, quiz slots, pass grade."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator

from ..backup import Backup, number, text
from ..cloze import GapAnswer, parse_gap
from ..findings import Finding
from ..registry import Context, check

NUMBER_RE = re.compile(r"^-?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$")
PLACEHOLDER_RE = re.compile(r"\{#\d+\}")


def iter_questions(backup: Backup) -> Iterator[ET.Element]:
    root = backup.xml("questions.xml")
    if root is None:
        return
    for q in root.iter("question"):
        # <question> also appears as a plain reference inside <multianswer>.
        if q.get("id") and q.find("qtype") is not None:
            yield q


def label(q: ET.Element) -> str:
    return f"Frage „{text(q, 'name')}“ (ID {q.get('id')})"


def stored_answers(q: ET.Element, qtype: str) -> list[tuple[str, float, str | None]]:
    plugin = q.find(f"plugin_qtype_{qtype}_question")
    if plugin is None:
        return []
    tolerances = {text(r, "answer"): text(r, "tolerance") for r in plugin.iterfind("numerical_records/numerical_record")}
    return [(text(a, "answertext") or "", number(a, "fraction"), tolerances.get(a.get("id")))
            for a in plugin.iterfind("answers/answer")]


def as_float(value: str | None) -> float | None:
    try:
        return float(value.strip().replace(",", ".")) if value is not None else None
    except ValueError:
        return None


def normalise(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def same_answer(qtype: str, answer: str, tolerance: str | None, expected: GapAnswer) -> bool:
    if qtype == "numerical" and expected.tolerance is not None:
        return (as_float(answer) == as_float(expected.answer)
                and as_float(tolerance or "0") == as_float(expected.tolerance))
    return normalise(answer) == normalise(expected.answer)


@check("QB-01")
def numerical_answers(ctx: Context) -> Iterator[Finding]:
    for q in iter_questions(ctx.backup):
        if text(q, "qtype") != "numerical":
            continue
        for answer, _fraction, _tolerance in stored_answers(q, "numerical"):
            value = answer.strip()
            if value != "*" and not NUMBER_RE.match(value):
                yield Finding("QB-01", label(q), f"Antwort „{answer}“ ist keine Zahl.")


def compare_gap(parent: ET.Element, sub: ET.Element, position: int) -> Iterator[Finding]:
    where = f"{label(parent)}, Lücke {position}"
    gap = parse_gap(text(sub, "questiontext") or "")
    if gap is None:
        yield Finding("QB-02", where, "Die Lückendefinition {…} der Teilfrage ist nicht lesbar.")
        return
    qtype = text(sub, "qtype") or ""
    if qtype != gap.qtype:
        yield Finding("QB-02", where, f"Typ ist „{qtype}“, laut Lückentext „{gap.qtype}“.")
        return
    stored = stored_answers(sub, qtype)
    if len(stored) != len(gap.answers):
        yield Finding("QB-02", where, f"{len(stored)} Antworten gespeichert, laut Lückentext {len(gap.answers)}.")
        return
    for (answer, fraction, tolerance), expected in zip(stored, gap.answers):
        if abs(fraction - expected.fraction) > 1e-6:
            yield Finding("QB-02", where,
                          f"Antwort „{answer}“: Bewertung {fraction:g}, laut Lückentext {expected.fraction:g}.")
        if not same_answer(qtype, answer, tolerance, expected):
            if expected.tolerance is None:
                detail = f"Antwort gespeichert als „{answer}“, laut Lückentext „{expected.answer}“."
            else:
                detail = (f"Antwort gespeichert als „{answer}“ (Toleranz {tolerance}), "
                          f"laut Lückentext „{expected.answer}“ (Toleranz {expected.tolerance}).")
            yield Finding("QB-02", where, detail)


@check("QB-02")
def cloze_consistency(ctx: Context) -> Iterator[Finding]:
    questions = {q.get("id"): q for q in iter_questions(ctx.backup)}
    for q in questions.values():
        if text(q, "qtype") != "multianswer":
            continue
        sequence = [s for s in (text(q, "plugin_qtype_multianswer_question/multianswer/sequence") or "").split(",") if s]
        placeholders = len(PLACEHOLDER_RE.findall(text(q, "questiontext") or ""))
        if placeholders != len(sequence):
            yield Finding("QB-02", label(q),
                          f"{placeholders} Platzhalter {{#n}} im Text, aber {len(sequence)} Teilfragen in sequence.")
        for position, subid in enumerate(sequence, 1):
            sub = questions.get(subid)
            if sub is None:
                yield Finding("QB-02", label(q), f"Teilfrage {subid} fehlt in questions.xml.")
                continue
            if text(sub, "parent") != q.get("id"):
                yield Finding("QB-02", label(q), f"Teilfrage {subid} hat parent={text(sub, 'parent')}.")
            yield from compare_gap(q, sub, position)


@check("QB-03")
def quiz_references(ctx: Context) -> Iterator[Finding]:
    root = ctx.backup.xml("questions.xml")
    entries = set() if root is None else {e.get("id") for e in root.iter("question_bank_entry")}
    for act in ctx.backup.activities():
        if act.modulename != "quiz":
            continue
        instance = ctx.backup.instance(act)
        if instance is None:
            continue
        for reference in instance.iter("question_reference"):
            entry = text(reference, "questionbankentryid")
            if entry not in entries:
                yield Finding("QB-03", act.label, f"Frageneintrag {entry} fehlt in questions.xml.")


@check("QB-04")
def quiz_pass_grade(ctx: Context) -> Iterator[Finding]:
    for act in ctx.backup.activities():
        if act.modulename != "quiz" or text(ctx.backup.module(act), "completionpassgrade") != "1":
            continue
        item = ctx.backup.main_grade_item(act)
        gradepass = number(item, "gradepass")
        grademax = number(item, "grademax")
        if not 0 < gradepass <= grademax:
            yield Finding("QB-04", act.label, f"gradepass={gradepass:g}, grademax={grademax:g}.")
