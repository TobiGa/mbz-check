"""Rules AVL-*: access restrictions (availability JSON) and activity completion."""

from __future__ import annotations

import json
from collections.abc import Iterator

from ..backup import NULL, Backup, text
from ..findings import Finding
from ..registry import Context, check

IGNORED_COMPLETION_FIELDS = {"completionexpected"}


def iter_availability(backup: Backup) -> Iterator[tuple[str, str]]:
    for act in backup.activities():
        raw = text(backup.module(act), "availability")
        if raw:
            yield act.label, raw
    for section in backup.sections():
        raw = text(backup.xml(f"{section.directory}/section.xml"), "availabilityjson")
        if raw:
            yield f"Abschnitt „{section.title}“ (ID {section.sectionid})", raw


def parsed_trees(backup: Backup) -> Iterator[tuple[str, dict]]:
    for where, raw in iter_availability(backup):
        try:
            tree = json.loads(raw)
        except ValueError:
            continue
        if isinstance(tree, dict):
            yield where, tree


def iter_leaves(tree: dict, negated: bool = False) -> Iterator[tuple[dict, bool]]:
    negated ^= str(tree.get("op", "")).startswith("!")
    children = tree.get("c")
    for child in children if isinstance(children, list) else []:
        if isinstance(child, dict) and "c" in child:
            yield from iter_leaves(child, negated)
        elif isinstance(child, dict):
            yield child, negated


def structure_errors(tree: object, root: bool = True) -> list[str]:
    if not isinstance(tree, dict):
        return ["Die Bedingungsgruppe ist kein Objekt."]
    errors = []
    op = tree.get("op")
    if op not in ("&", "|", "!&", "!|"):
        errors.append(f"Ungültiger Operator op={op!r}.")
    children = tree.get("c")
    if not isinstance(children, list):
        return errors + ["„c“ fehlt oder ist keine Liste."]
    if root:
        if op in ("&", "!|"):
            showc = tree.get("showc")
            if not (isinstance(showc, list) and len(showc) == len(children)
                    and all(isinstance(s, bool) for s in showc)):
                errors.append("„showc“ muss eine Liste mit einem true/false je Bedingung sein.")
        elif not isinstance(tree.get("show"), bool):
            errors.append("„show“ (true/false) fehlt.")
    for child in children:
        if isinstance(child, dict) and "c" in child:
            errors += structure_errors(child, root=False)
        elif not (isinstance(child, dict) and isinstance(child.get("type"), str)):
            errors.append(f"Bedingung ohne „type“: {child!r}.")
    return errors


def grade_items_by_id(backup: Backup) -> dict[str, str | None]:
    items = {}
    for name in backup.files:
        if name.endswith("grades.xml") or name == "gradebook.xml":
            root = backup.xml(name)
            if root is not None:
                items.update({item.get("id"): text(item, "gradetype") for item in root.iter("grade_item")})
    return items


@check("AVL-01")
def valid_json(ctx: Context) -> Iterator[Finding]:
    for where, raw in iter_availability(ctx.backup):
        try:
            tree = json.loads(raw)
        except ValueError as error:
            yield Finding("AVL-01", where, f"Kein gültiges JSON: {error}.")
            continue
        errors = structure_errors(tree)
        if errors:
            yield Finding("AVL-01", where, " ".join(errors))


@check("AVL-02")
def references_resolve(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    cmids = {a.moduleid for a in b.activities()}
    gradeitems = grade_items_by_id(b)
    groups_root = b.xml("groups.xml")
    groups = set() if groups_root is None else {g.get("id") for g in groups_root.iter("group")}
    groupings = set() if groups_root is None else {g.get("id") for g in groups_root.iter("grouping")}
    for where, tree in parsed_trees(b):
        for leaf, _negated in iter_leaves(tree):
            kind = leaf.get("type")
            if kind == "completion" and leaf.get("cm") != -1 and str(leaf.get("cm")) not in cmids:
                yield Finding("AVL-02", where, f"Aktivität {leaf.get('cm')} ist nicht in der Sicherung.")
            elif kind == "grade" and str(leaf.get("id")) not in gradeitems:
                yield Finding("AVL-02", where, f"Bewertungsaspekt {leaf.get('id')} ist nicht in der Sicherung.")
            elif kind == "group" and "id" in leaf and str(leaf["id"]) not in groups:
                yield Finding("AVL-02", where, f"Gruppe {leaf['id']} ist nicht in der Sicherung.")
            elif kind == "grouping" and str(leaf.get("id")) not in groupings:
                yield Finding("AVL-02", where, f"Gruppierung {leaf.get('id')} ist nicht in der Sicherung.")


@check("AVL-03")
def completion_condition_targets(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    modules = {a.moduleid: a for a in b.activities()}
    course_completion = text(b.course(), "enablecompletion") == "1"
    course_reported = False
    for where, tree in parsed_trees(b):
        for leaf, _negated in iter_leaves(tree):
            if leaf.get("type") != "completion":
                continue
            if not course_completion and not course_reported:
                course_reported = True
                yield Finding("AVL-03", "course/course.xml", "Die Abschlussverfolgung im Kurs ist aus (enablecompletion=0).")
            target = modules.get(str(leaf.get("cm")))
            if target is not None and text(b.module(target), "completion") in (None, "0"):
                yield Finding("AVL-03", where, f"Zielaktivität {target.label} hat keine Abschlussverfolgung.")


@check("AVL-04")
def automatic_completion_has_criterion(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    for act in b.activities():
        module = b.module(act)
        if text(module, "completion") != "2":
            continue
        if (text(module, "completionview") == "1" or text(module, "completiongradeitemnumber") is not None
                or text(module, "completionpassgrade") == "1"):
            continue
        instance = b.instance(act)
        if instance is not None and any(
                child.tag.startswith("completion") and child.tag not in IGNORED_COMPLETION_FIELDS
                and (child.text or "").strip() not in ("", "0", NULL)
                for child in instance):
            continue
        yield Finding("AVL-04", act.label, "completion=2, aber keine Abschlussbedingung gesetzt.")


@check("AVL-05")
def satisfiable(ctx: Context) -> Iterator[Finding]:
    gradetypes = grade_items_by_id(ctx.backup)
    for where, tree in parsed_trees(ctx.backup):
        for leaf, negated in iter_leaves(tree):
            if negated:
                continue
            if leaf.get("type") == "date" and leaf.get("d") == "<" and isinstance(leaf.get("t"), int) \
                    and leaf["t"] < ctx.now:
                yield Finding("AVL-05", where, "Das „bis“-Datum liegt in der Vergangenheit.")
            if leaf.get("type") == "grade" and gradetypes.get(str(leaf.get("id"))) in ("0", "3"):
                yield Finding("AVL-05", where, f"Bewertungsaspekt {leaf.get('id')} vergibt keine Punkte.")
