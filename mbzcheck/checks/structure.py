"""Rules STR-*: archive layout, XML, contents list, IDs, files, user data, version."""

from __future__ import annotations

from collections.abc import Iterator

from ..backup import MAIN, text
from ..findings import Finding
from ..registry import Context, check

REQUIRED_ACTIVITY_FILES = ("module.xml", "grades.xml", "inforef.xml", "roles.xml")
EMPTY_HASH = "da39a3ee5e6b4b0d3255bfef95601890afd80709"


@check("STR-01")
def archive_root(ctx: Context) -> Iterator[Finding]:
    if ctx.backup.nested_root:
        yield Finding("STR-01", ctx.backup.nested_root,
                      f"moodle_backup.xml liegt im Unterordner „{ctx.backup.nested_root}“.")


@check("STR-02")
def wellformed_xml(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    for name in sorted(n for n in b.files if n.endswith(".xml")):
        b.xml(name)
    for name, error in sorted(b.xml_errors.items()):
        yield Finding("STR-02", name, error)


@check("STR-03")
def backup_type(ctx: Context) -> Iterator[Finding]:
    main = ctx.backup.main()
    if main is None:
        return
    detail = main.find("information/details/detail")
    if text(detail, "type") != "course":
        yield Finding("STR-03", MAIN, f"type ist „{text(detail, 'type')}“, erwartet „course“.")
    if text(detail, "format") != "moodle2":
        yield Finding("STR-03", MAIN, f"format ist „{text(detail, 'format')}“, erwartet „moodle2“.")


@check("STR-04")
def contents_match_folders(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    listed = set()
    for act in b.activities():
        listed.add(act.directory)
        required = (*REQUIRED_ACTIVITY_FILES, f"{act.modulename}.xml")
        missing = [f for f in required if not b.has(f"{act.directory}/{f}")]
        if missing:
            yield Finding("STR-04", act.directory, "Fehlende Dateien: " + ", ".join(missing) + ".")
    for section in b.sections():
        listed.add(section.directory)
        if not b.has(f"{section.directory}/section.xml"):
            yield Finding("STR-04", section.directory, "Fehlende Datei: section.xml.")
    present = {"/".join(n.split("/")[:2]) for n in b.files
               if n.startswith(("activities/", "sections/")) and n.count("/") >= 2}
    for directory in sorted(present - listed):
        yield Finding("STR-04", directory, "Der Ordner steht nicht im Inhaltsverzeichnis von moodle_backup.xml.")


@check("STR-05")
def ids_consistent(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    activities = b.activities()
    section_ids = {s.sectionid for s in b.sections()}
    by_section: dict[str, set[str]] = {}
    for act in activities:
        by_section.setdefault(act.sectionid, set()).add(act.moduleid)
        expected_dir = f"activities/{act.modulename}_{act.moduleid}"
        if act.directory != expected_dir:
            yield Finding("STR-05", act.directory, f"Ordnername passt nicht zur ID – erwartet „{expected_dir}“.")
        if act.sectionid not in section_ids:
            yield Finding("STR-05", act.label, f"Abschnitt {act.sectionid} steht nicht im Inhaltsverzeichnis.")
        module = b.module(act)
        if module is None:
            continue
        if module.get("id") != act.moduleid:
            yield Finding("STR-05", act.label, f"module.xml hat id={module.get('id')}.")
        if text(module, "sectionid") != act.sectionid:
            yield Finding("STR-05", act.label, f"module.xml hat sectionid={text(module, 'sectionid')}.")
        if text(module, "modulename") != act.modulename:
            yield Finding("STR-05", act.label, f"module.xml hat modulename={text(module, 'modulename')}.")
    for section in b.sections():
        root = b.xml(f"{section.directory}/section.xml")
        if root is None:
            continue
        if root.get("id") != section.sectionid:
            yield Finding("STR-05", section.directory, f"section.xml hat id={root.get('id')}.")
        sequence = {s for s in (text(root, "sequence") or "").split(",") if s}
        expected = by_section.get(section.sectionid, set())
        if sequence - expected:
            yield Finding("STR-05", section.directory,
                          "sequence enthält fremde Aktivitäten: " + ", ".join(sorted(sequence - expected)) + ".")
        if expected - sequence:
            yield Finding("STR-05", section.directory,
                          "Aktivitäten fehlen in sequence: " + ", ".join(sorted(expected - sequence)) + ".")


@check("STR-06")
def file_references(ctx: Context) -> Iterator[Finding]:
    b = ctx.backup
    root = b.xml("files.xml")
    if root is None:
        if not b.has("files.xml"):
            yield Finding("STR-06", "files.xml", "files.xml fehlt.")
        return
    ids = set()
    for file in root.iterfind("file"):
        ids.add(file.get("id"))
        contenthash = text(file, "contenthash") or ""
        blob = f"files/{contenthash[:2]}/{contenthash}"
        if contenthash and contenthash != EMPTY_HASH and not b.has(blob):
            yield Finding("STR-06", blob, f"Inhalt der Datei „{text(file, 'filename')}“ fehlt.")
    for name in sorted(n for n in b.files if n.endswith("inforef.xml")):
        inforef = b.xml(name)
        if inforef is None:
            continue
        for fileid in inforef.iterfind("fileref/file/id"):
            if fileid.text not in ids:
                yield Finding("STR-06", name, f"Datei-ID {fileid.text} fehlt in files.xml.")


@check("STR-07")
def user_data(ctx: Context) -> Iterator[Finding]:
    main = ctx.backup.main()
    if main is None:
        return
    for setting in main.iterfind("information/settings/setting"):
        if (text(setting, "level"), text(setting, "name"), text(setting, "value")) == ("root", "users", "1"):
            yield Finding("STR-07", MAIN, "Die Einstellung „users“ ist 1.")


@check("STR-08")
def backup_version(ctx: Context) -> Iterator[Finding]:
    version = text(ctx.backup.main(), "information/backup_version")
    if version and version.isdigit() and int(version) > ctx.whitelist.backup_version:
        yield Finding("STR-08", MAIN,
                      f"backup_version {version}, mebis kann {ctx.whitelist.backup_version} ({ctx.whitelist.release}).")
