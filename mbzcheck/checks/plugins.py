"""Rules WL-*: only plugins that exist on mebis (from whitelist.json)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterator

from ..backup import Backup, text
from ..findings import Finding
from ..registry import Context, check
from .assign import assignments
from .availability import iter_leaves, parsed_trees
from .questions import iter_questions


def iter_blocks(backup: Backup) -> Iterator[tuple[str, str, ET.Element]]:
    for name in sorted(n for n in backup.files if n.endswith("/block.xml")):
        root = backup.xml(name)
        blockname = text(root, "blockname")
        if root is not None and blockname:
            yield name, blockname, root


def newer(ctx: Context, ptype: str, name: str, version: str | None, where: str) -> Iterator[Finding]:
    known = ctx.whitelist.version(ptype, name)
    if version and version.isdigit() and known and int(version) > known:
        yield Finding("WL-06", where, f"{ptype}_{name}: Version {version} in der Sicherung, mebis hat {known}.")


@check("WL-01")
def activity_types(ctx: Context) -> Iterator[Finding]:
    for act in ctx.backup.activities():
        if not ctx.whitelist.has("mod", act.modulename):
            yield Finding("WL-01", act.label, f"Aktivitätstyp „{act.modulename}“ ist in mebis nicht verfügbar.")


@check("WL-02")
def block_types(ctx: Context) -> Iterator[Finding]:
    for name, blockname, _root in iter_blocks(ctx.backup):
        if not ctx.whitelist.has("block", blockname):
            yield Finding("WL-02", name, f"Blocktyp „{blockname}“ ist in mebis nicht verfügbar.")


@check("WL-03")
def course_format(ctx: Context) -> Iterator[Finding]:
    course_format = text(ctx.backup.course(), "format")
    if course_format and not ctx.whitelist.has("format", course_format):
        yield Finding("WL-03", "course/course.xml", f"Kursformat „{course_format}“ ist in mebis nicht verfügbar.")


@check("WL-04")
def assign_subplugins(ctx: Context) -> Iterator[Finding]:
    for act, _instance, config in assignments(ctx):
        for (subtype, plugin, name), value in sorted(config.items()):
            if (name == "enabled" and value == "1" and subtype in ("assignsubmission", "assignfeedback")
                    and not ctx.whitelist.has(subtype, plugin)):
                yield Finding("WL-04", act.label, f"{subtype}_{plugin} ist in mebis nicht verfügbar.")


@check("WL-05")
def availability_types(ctx: Context) -> Iterator[Finding]:
    for where, tree in parsed_trees(ctx.backup):
        for leaf, _negated in iter_leaves(tree):
            kind = leaf.get("type")
            if isinstance(kind, str) and not ctx.whitelist.has("availability", kind):
                yield Finding("WL-05", where, f"Voraussetzungstyp „{kind}“ ist in mebis nicht verfügbar.")


@check("WL-06")
def plugin_versions(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    for act in b.activities():
        module = b.module(act)
        yield from newer(ctx, "mod", act.modulename, None if module is None else module.get("version"), act.label)
    for name, blockname, root in iter_blocks(b):
        yield from newer(ctx, "block", blockname, root.get("version"), name)


@check("WL-07")
def question_types(ctx: Context) -> Iterator[Finding]:
    counts = Counter(text(q, "qtype") or "" for q in iter_questions(ctx.backup))
    for qtype, count in sorted(counts.items()):
        if not ctx.whitelist.has("qtype", qtype):
            yield Finding("WL-07", "questions.xml", f"Fragetyp „{qtype}“ ({count} Frage(n)) ist in mebis nicht verfügbar.")
