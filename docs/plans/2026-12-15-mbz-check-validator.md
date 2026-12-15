# mbz-check validator (part 1 of 2) Implementation Plan

> **For implementers:** Execute this plan task-by-task. Steps use checkbox
> (`- [ ]`) syntax for tracking. Run commands via the operations of skill
> `moodle-dev-scripts`; code checks only in Finalize mode (skill `moodle-finalize`).

**Goal:** A standard-library-only Python validator (`validate_mbz.py`) that checks Moodle course
backups (`.mbz`) against all v1 rules of the spec and prints a German report for teachers, plus
the Moodle CLI script that exports the mebis plugin whitelist.

**Architecture:** `mbzcheck/backup.py` loads the archive into memory and offers typed accessors;
each rule is one generator function registered with `@check("<ID>")` in a module per rule group
under `mbzcheck/checks/`; `validator.validate()` runs every check isolated and collects `Finding`s;
`report.py` renders German text or JSON; `cli.py` maps findings to exit codes. Tests build minimal
synthetic backups with `tests/builder.py`, so no real course data is needed.

**Tech Stack:** Python ≥ 3.11 (stdlib only: `tarfile`, `zipfile`, `xml.etree`, `json`, `re`,
`html`); pytest (dev only); PHP 8.3 Moodle CLI script for Moodle 5.2.6.

**Part 2 (separate plan, after this one):** `template.mbz` (generated on dev_502), `build.py`,
`dist/prompt_kurz.md`, `skill/SKILL.md` + zip, German `README.md`, template-based fixtures and the
restore integration test.

## Global Constraints

- Target platform: Moodle **5.2.6** (`master_502` = `develop_502` in `~/docker_mbsmoodle_dev_502`), backup `VERSION` = `2026042000`, `RELEASE` = `5.2`.
- Whitelist always from the 5.2 environment, never from 5.3.
- Enabled states, badge and competency settings from the production admin preset `mbsconfig/tool_easyconfig/config/config.xml` (`--preset`); dev differs (e.g. `mod_h5pactivity` is disabled on production only).
- Validator: Python standard library only (must run in the claude.ai sandbox).
- All teacher-facing text (rule titles, fix hints, report) in German; rule IDs stay visible.
- Exit codes: `0` no errors (warnings allowed), `1` errors found, `2` archive unreadable.
- The validator never crashes on broken input; a failing check becomes an error finding "Konnte nicht geprüft werden …".
- Original sample MBZ files are never committed (real teacher content, user IDs).
- Commit messages: no ticket number (own repo), English, imperative, subject line only.

## File structure

```text
mbz-check/
  .gitignore
  pytest.ini
  requirements-dev.txt
  validate_mbz.py              entry point (Task 8)
  export_whitelist.php         Moodle CLI (Task 9)
  whitelist.json               generated on dev_502 (Task 9)
  mbzcheck/
    __init__.py                __version__
    rules.py                   rule catalogue (single source of truth)
    backup.py                  archive loading + XML accessors
    whitelist.py               whitelist.json wrapper
    findings.py                Finding
    registry.py                Context, @check, REGISTRY
    validator.py               validate()
    cloze.py                   port of qtype_multianswer_extract_question (Task 4)
    report.py                  German text / JSON (Task 8)
    cli.py                     argument parsing, exit codes (Task 8)
    checks/
      __init__.py              imports all check modules
      structure.py  assign.py  questions.py  availability.py  badges.py  plugins.py
  tests/
    conftest.py
    builder.py                 synthetic course backups
    data/whitelist.json        small test whitelist
    test_core.py  test_structure.py  test_assign.py  test_cloze.py  test_questions.py
    test_availability.py  test_badges.py  test_plugins.py  test_cli.py
```

---

### Task 1: Core: rules, backup loader, registry, validator, test builder

**Files:**
- Create: `.gitignore`, `pytest.ini`, `requirements-dev.txt`
- Create: `mbzcheck/__init__.py`, `mbzcheck/rules.py`, `mbzcheck/backup.py`, `mbzcheck/whitelist.py`, `mbzcheck/findings.py`, `mbzcheck/registry.py`, `mbzcheck/validator.py`, `mbzcheck/checks/__init__.py`
- Create: `tests/conftest.py`, `tests/builder.py`, `tests/data/whitelist.json`, `tests/test_core.py`
- Modify: `docs/specs/2026-12-14-mbz-check-design.md` (rules live in `mbzcheck/rules.py`, not `rules.yml`; STR-03 split into STR-03 error + STR-08 warning)

**Interfaces:**
- Produces:
  - `mbzcheck.backup`: `NULL = "$@NULL@$"`, `MAIN = "moodle_backup.xml"`, `ArchiveError`, `text(element, path) -> str | None`, `number(element, path, default=0.0) -> float`, dataclasses `Activity(moduleid, sectionid, modulename, directory, title)` with `.label`, `Section(sectionid, directory, title)`, class `Backup` with `from_path(path)`, `from_files(files)`, `files: dict[str, bytes]`, `nested_root: str`, `xml_errors: dict[str, str]`, `has(name)`, `xml(name)`, `main()`, `course()`, `activities()`, `sections()`, `module(act)`, `instance(act)`, `grade_items(act)`, `main_grade_item(act)`.
  - `mbzcheck.whitelist.Whitelist` with `load(path)`, `release`, `generated`, `backup_version`, `has(ptype, name)`, `version(ptype, name)`, `course_badge_criteria`, `course_badges_enabled`.
  - `mbzcheck.findings.Finding(rule, where, detail, severity_override=None)` with `.severity`.
  - `mbzcheck.registry`: `Context(backup, whitelist, now)`, `check(rule_id)` decorator, `REGISTRY: list[tuple[str, Check]]`.
  - `mbzcheck.validator.validate(backup, whitelist, now=None) -> list[Finding]`.
  - `mbzcheck.rules`: `RULES_VERSION`, `Rule(id, severity, group, title, fix)`, `RULES: dict[str, Rule]`.
  - Tests: fixtures `whitelist`, `course` (a `CourseBuilder` from `base_course()`), `rules_of(source) -> set[str]` accepting a `CourseBuilder`, a `dict[str, bytes]` or a `Backup`; `builder.NOW = 1_800_000_000`; builder helpers `Activity`, `CourseBuilder`, `grade_item`, `set_config`, `question`, `entry`, `numerical`, `multichoice`, `multianswer`, `base_questions`, `badge`, `activity_badge`, `WHITELIST`.

- [ ] **Step 1: Project files and virtualenv**

`.gitignore`:
```text
.venv/
__pycache__/
.pytest_cache/
dist/
```

`pytest.ini`:
```ini
[pytest]
testpaths = tests
```

`requirements-dev.txt`:
```text
pytest>=8
```

Run: `cd ~/mbz-check && python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.txt && .venv/bin/pytest --version`
(Without `python3-venv`: `uv venv .venv && uv pip install -p .venv -r requirements-dev.txt`.)
Expected: `pytest 8.x.x`

- [ ] **Step 2: Test builder and test whitelist**

`tests/data/whitelist.json`:
```json
{
  "generated": "2026-12-15T10:00:00+00:00",
  "release": "5.2.6 (Build: 20261207)",
  "backup_version": 2026042000,
  "course_badges_enabled": true,
  "course_badge_criteria": [0, 1, 2, 4, 7, 9],
  "plugins": {
    "mod": {
      "assign": {"version": 2026042000, "enabled": true, "standard": true},
      "quiz": {"version": 2026042000, "enabled": true, "standard": true},
      "page": {"version": 2026042000, "enabled": true, "standard": true},
      "label": {"version": 2026042000, "enabled": true, "standard": true}
    },
    "block": {"html": {"version": 2026042000, "enabled": true, "standard": true}},
    "format": {"topics": {"version": 2026042000, "enabled": true, "standard": true}},
    "qtype": {
      "numerical": {"version": 2026042000, "enabled": true, "standard": true},
      "multichoice": {"version": 2026042000, "enabled": true, "standard": true},
      "multianswer": {"version": 2026042000, "enabled": true, "standard": true},
      "shortanswer": {"version": 2026042000, "enabled": true, "standard": true}
    },
    "assignsubmission": {
      "onlinetext": {"version": 2026042000, "enabled": true, "standard": true},
      "file": {"version": 2026042000, "enabled": true, "standard": true}
    },
    "assignfeedback": {
      "aif": {"version": 2026042000, "enabled": true, "standard": false},
      "comments": {"version": 2026042000, "enabled": true, "standard": true}
    },
    "availability": {
      "completion": {"version": 2026042000, "enabled": true, "standard": true},
      "date": {"version": 2026042000, "enabled": true, "standard": true},
      "grade": {"version": 2026042000, "enabled": true, "standard": true},
      "group": {"version": 2026042000, "enabled": true, "standard": true},
      "grouping": {"version": 2026042000, "enabled": true, "standard": true}
    }
  }
}
```

`tests/builder.py`:
```python
"""Builds minimal Moodle 5.2 course backups for the tests."""

from __future__ import annotations

import io
import tarfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

NULL = "$@NULL@$"
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n'
NOW = 1_800_000_000
WHITELIST = Path(__file__).resolve().parent / "data" / "whitelist.json"


def fields(values: dict) -> str:
    return "".join(f"<{key}>{escape(str(value))}</{key}>" for key, value in values.items())


def module_fields(modname: str, sectionid: int) -> dict:
    return {
        "modulename": modname, "sectionid": sectionid, "sectionnumber": 0, "idnumber": "",
        "added": 1, "score": 0, "indent": 0, "visible": 1, "visibleoncoursepage": 1,
        "visibleold": 1, "groupmode": 0, "groupingid": 0, "completion": 0,
        "completiongradeitemnumber": NULL, "completionpassgrade": 0, "completionview": 0,
        "completionexpected": 0, "availability": NULL,
    }


def grade_item(itemid: int, modname: str, instance: int, **overrides) -> dict:
    values = {
        "id": itemid, "itemtype": "mod", "itemmodule": modname, "iteminstance": instance,
        "itemnumber": 0, "gradetype": 1, "grademax": "100.00000", "grademin": "0.00000",
        "gradepass": "0.00000", "hidden": 0,
    }
    values.update(overrides)
    return values


@dataclass
class Activity:
    modname: str
    cmid: int
    sectionid: int = 100
    module: dict = field(default_factory=dict)
    plugin: dict = field(default_factory=dict)
    configs: list = field(default_factory=list)
    slots: list = field(default_factory=list)
    grade_items: list = field(default_factory=list)
    version: int = 2026042000

    @property
    def directory(self) -> str:
        return f"activities/{self.modname}_{self.cmid}"


def set_config(activity: Activity, subtype: str, plugin: str, name: str, value: str | None) -> None:
    activity.configs = [c for c in activity.configs if c[:3] != (subtype, plugin, name)]
    if value is not None:
        activity.configs.append((subtype, plugin, name, value))


def question(qid: int, qtype: str, questiontext: str, plugin_xml: str, *, parent: int = 0) -> str:
    values = {
        "parent": parent, "name": f"Frage {qid}", "questiontext": questiontext,
        "questiontextformat": 1, "generalfeedback": "", "generalfeedbackformat": 1,
        "defaultmark": "1.0000000", "penalty": "0.3333333", "qtype": qtype, "length": 1,
        "stamp": f"test+{qid}",
    }
    return f'<question id="{qid}">{fields(values)}{plugin_xml}</question>'


def entry(entryid: int, question_xml: str) -> str:
    return (
        f'<question_bank_entry id="{entryid}">'
        f'{fields({"questioncategoryid": 10, "idnumber": NULL, "ownerid": 2, "nextversion": 2})}'
        f'<question_version><question_versions id="{entryid}">'
        f'{fields({"version": 1, "status": "ready"})}<questions>{question_xml}</questions>'
        f'</question_versions></question_version></question_bank_entry>'
    )


def numerical(qid: int, answers: list[tuple[str, float, str]]) -> str:
    answer_xml = record_xml = ""
    for i, (answer, fraction, tolerance) in enumerate(answers):
        aid = qid * 10 + i
        answer_xml += f'<answer id="{aid}">' + fields({
            "answertext": answer, "answerformat": 0, "fraction": f"{fraction:.7f}",
            "feedback": "", "feedbackformat": 1,
        }) + "</answer>"
        record_xml += f'<numerical_record id="{aid}">{fields({"answer": aid, "tolerance": tolerance})}</numerical_record>'
    return (
        f"<plugin_qtype_numerical_question><answers>{answer_xml}</answers>"
        f"<numerical_units></numerical_units><numerical_options></numerical_options>"
        f"<numerical_records>{record_xml}</numerical_records></plugin_qtype_numerical_question>"
    )


def multichoice(qid: int, answers: list[tuple[str, float]], single: int = 1) -> str:
    answer_xml = "".join(
        f'<answer id="{qid * 10 + i}">' + fields({
            "answertext": answer, "answerformat": 1, "fraction": f"{fraction:.7f}",
            "feedback": "", "feedbackformat": 1,
        }) + "</answer>"
        for i, (answer, fraction) in enumerate(answers)
    )
    options = fields({"layout": 0, "single": single, "shuffleanswers": 0})
    return (
        f"<plugin_qtype_multichoice_question><answers>{answer_xml}</answers>"
        f'<multichoice id="{qid}">{options}</multichoice></plugin_qtype_multichoice_question>'
    )


def multianswer(qid: int, sequence: list[int]) -> str:
    values = {"question": qid, "sequence": ",".join(str(s) for s in sequence)}
    return (
        f'<plugin_qtype_multianswer_question><multianswer id="{qid}">{fields(values)}'
        f"</multianswer></plugin_qtype_multianswer_question>"
    )


def base_questions() -> list[str]:
    return [
        entry(500, question(5000, "numerical", "<p>Wie viel ist 2 + 3?</p>",
                            numerical(5000, [("5", 1, "0")]))),
        entry(501, question(5001, "multianswer", "<p>2 + 3 = {#1}, Hauptstadt: {#2}</p>",
                            multianswer(5001, [5002, 5003]))),
        entry(502, question(5002, "numerical", "{1:NUMERICAL:=5:0#Richtig}",
                            numerical(5002, [("5", 1, "0")]), parent=5001)),
        entry(503, question(5003, "multichoice", "{1:MULTICHOICE:=Berlin#Richtig~Paris#Falsch}",
                            multichoice(5003, [("Berlin", 1), ("Paris", 0)]), parent=5001)),
    ]


def badge(badgeid: int, criteria: list[tuple[int, list[tuple[str, object]]]], status: int = 0) -> str:
    criteria_xml = ""
    for i, (ctype, params) in enumerate([(0, []), *criteria]):
        cid = badgeid * 10 + i
        params_xml = "".join(
            f'<parameter id="{cid * 10 + j}">'
            + fields({"critid": cid, "name": name, "value": value, "criteriatype": ctype})
            + "</parameter>"
            for j, (name, value) in enumerate(params)
        )
        crit = fields({"badgeid": badgeid, "criteriatype": ctype, "method": 1,
                       "description": "", "descriptionformat": 1})
        criteria_xml += f'<criterion id="{cid}">{crit}<parameters>{params_xml}</parameters></criterion>'
    info = fields({"name": f"Badge {badgeid}", "description": "", "type": 2, "courseid": 1,
                   "status": status})
    return f'<badge id="{badgeid}">{info}<criteria>{criteria_xml}</criteria></badge>'


def activity_badge(badgeid: int, *cmids: int) -> str:
    return badge(badgeid, [(1, [(f"module_{cmid}", cmid) for cmid in cmids])])


class CourseBuilder:
    def __init__(self) -> None:
        self.backup_version = 2026042000
        self.backup_type = "course"
        self.format = "topics"
        self.enablecompletion = 1
        self.users = 0
        self.sections: dict[int, dict] = {100: {"number": 0, "availabilityjson": NULL}}
        self.sequences: dict[int, str] = {}
        self.activities: list[Activity] = []
        self.questions: list[str] = []
        self.badges: list[str] = []
        self.files_xml = ""
        self.groups_xml = "<groups><groupings></groupings></groups>"

    def add(self, activity: Activity) -> Activity:
        self.activities.append(activity)
        return activity

    def activity(self, cmid: int) -> Activity:
        return next(a for a in self.activities if a.cmid == cmid)

    def build_files(self) -> dict[str, bytes]:
        files: dict[str, str] = {}
        activities_xml = sections_xml = ""
        for a in self.activities:
            activities_xml += "<activity>" + fields({
                "moduleid": a.cmid, "sectionid": a.sectionid, "modulename": a.modname,
                "title": a.plugin.get("name", a.modname), "directory": a.directory, "insubsection": "",
            }) + "</activity>"
            module = module_fields(a.modname, a.sectionid) | a.module
            files[f"{a.directory}/module.xml"] = f'<module id="{a.cmid}" version="{a.version}">{fields(module)}</module>'
            configs = "".join(
                f'<plugin_config id="{i}">{fields({"plugin": p, "subtype": s, "name": n, "value": v})}</plugin_config>'
                for i, (s, p, n, v) in enumerate(a.configs)
            )
            slots = "".join(
                f'<question_instance id="{i}">{fields({"slot": i + 1, "page": 1, "maxmark": "1.0000000"})}'
                f'<question_reference id="{i}">'
                f'{fields({"component": "mod_quiz", "questionarea": "slot", "questionbankentryid": e, "version": NULL})}'
                f"</question_reference></question_instance>"
                for i, e in enumerate(a.slots)
            )
            inner = fields(a.plugin)
            if a.configs:
                inner += f"<plugin_configs>{configs}</plugin_configs>"
            if a.slots:
                inner += f"<question_instances>{slots}</question_instances>"
            files[f"{a.directory}/{a.modname}.xml"] = (
                f'<activity id="{a.cmid}" moduleid="{a.cmid}" modulename="{a.modname}" contextid="{a.cmid + 10000}">'
                f'<{a.modname} id="{a.cmid}">{inner}</{a.modname}></activity>'
            )
            items = "".join(
                f'<grade_item id="{g["id"]}">{fields({k: v for k, v in g.items() if k != "id"})}'
                f"<grade_grades></grade_grades></grade_item>"
                for g in a.grade_items
            )
            files[f"{a.directory}/grades.xml"] = (
                f"<activity_gradebook><grade_items>{items}</grade_items><grade_letters></grade_letters></activity_gradebook>"
            )
            files[f"{a.directory}/inforef.xml"] = "<inforef></inforef>"
            files[f"{a.directory}/roles.xml"] = "<roles><role_overrides></role_overrides><role_assignments></role_assignments></roles>"
        for sid, section in self.sections.items():
            sections_xml += "<section>" + fields({
                "sectionid": sid, "title": f"Abschnitt {sid}", "directory": f"sections/section_{sid}",
                "parentcmid": "", "modname": "",
            }) + "</section>"
            sequence = self.sequences.get(sid, ",".join(str(a.cmid) for a in self.activities if a.sectionid == sid))
            files[f"sections/section_{sid}/section.xml"] = f'<section id="{sid}">' + fields({
                "number": section["number"], "name": f"Abschnitt {sid}", "summary": "", "summaryformat": 1,
                "sequence": sequence, "visible": 1, "availabilityjson": section["availabilityjson"],
            }) + "</section>"
            files[f"sections/section_{sid}/inforef.xml"] = "<inforef></inforef>"
        info = fields({
            "name": "test.mbz", "moodle_version": 2026042006, "moodle_release": "5.2.6",
            "backup_version": self.backup_version, "backup_release": "5.2",
            "original_course_format": self.format,
        })
        details = f'<details><detail backup_id="test">{fields({"type": self.backup_type, "format": "moodle2", "interactive": 1, "mode": 10})}</detail></details>'
        course = fields({"courseid": 1, "title": "Test", "directory": "course"})
        contents = f"<contents><activities>{activities_xml}</activities><sections>{sections_xml}</sections><course>{course}</course></contents>"
        settings = f"<settings><setting>{fields({'level': 'root', 'name': 'users', 'value': self.users})}</setting></settings>"
        files["moodle_backup.xml"] = f"<moodle_backup><information>{info}{details}{contents}{settings}</information></moodle_backup>"
        files["course/course.xml"] = '<course id="1" contextid="2">' + fields({
            "shortname": "Test", "fullname": "Testkurs", "format": self.format,
            "enablecompletion": self.enablecompletion,
        }) + "</course>"
        files["course/inforef.xml"] = "<inforef></inforef>"
        files["files.xml"] = f"<files>{self.files_xml}</files>"
        category = fields({"name": "Standard", "contextid": 2, "contextlevel": 50, "parent": 0})
        files["questions.xml"] = (
            f'<question_categories><question_category id="10">{category}'
            f'<question_bank_entries>{"".join(self.questions)}</question_bank_entries>'
            f"</question_category></question_categories>"
        )
        files["badges.xml"] = f"<badges>{''.join(self.badges)}</badges>"
        files["groups.xml"] = self.groups_xml
        files["gradebook.xml"] = "<gradebook><grade_categories></grade_categories><grade_items></grade_items></gradebook>"
        return {name: (HEAD + content).encode("utf-8") for name, content in files.items()}

    def write(self, path: Path, *, archive: str = "tgz", root: str = "") -> Path:
        files = self.build_files()
        if archive == "zip":
            with zipfile.ZipFile(path, "w") as zipped:
                for name, content in files.items():
                    zipped.writestr(root + name, content)
        else:
            with tarfile.open(path, "w:gz") as tar:
                for name, content in files.items():
                    info = tarfile.TarInfo(root + name)
                    info.size = len(content)
                    tar.addfile(info, io.BytesIO(content))
        return path


def base_course() -> CourseBuilder:
    """A course that passes every rule without errors or warnings."""
    course = CourseBuilder()
    course.add(Activity(
        "assign", 200,
        plugin={"name": "Aufsatz", "grade": 100, "markingworkflow": 0, "submissiondrafts": 0,
                "allowsubmissionsfromdate": 0, "duedate": 0, "cutoffdate": 0, "gradingduedate": 0,
                "completionsubmit": 0},
        configs=[
            ("assignsubmission", "onlinetext", "enabled", "1"),
            ("assignsubmission", "file", "enabled", "0"),
            ("assignfeedback", "aif", "enabled", "1"),
            ("assignfeedback", "aif", "prompt", "Gib hilfreiches Feedback."),
            ("assignfeedback", "aif", "autogenerate", "1"),
        ],
        grade_items=[grade_item(20, "assign", 200)],
    ))
    course.add(Activity(
        "quiz", 300,
        module={"completion": 2, "completionpassgrade": 1, "completiongradeitemnumber": 0},
        plugin={"name": "Test", "grade": "10.00000", "sumgrades": "2.00000"},
        slots=[500, 501],
        grade_items=[grade_item(30, "quiz", 300, grademax="10.00000", gradepass="5.00000")],
    ))
    course.add(Activity(
        "page", 400,
        module={"completion": 2, "completionview": 1,
                "availability": '{"op":"&","showc":[true],"c":[{"type":"completion","cm":300,"e":1}]}'},
        plugin={"name": "Lösungen", "content": "<p>Text</p>"},
    ))
    course.questions = base_questions()
    return course
```

`tests/conftest.py`:
```python
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import pytest  # noqa: E402

from builder import NOW, WHITELIST, base_course  # noqa: E402
from mbzcheck.backup import Backup  # noqa: E402
from mbzcheck.validator import validate  # noqa: E402
from mbzcheck.whitelist import Whitelist  # noqa: E402


@pytest.fixture
def whitelist() -> Whitelist:
    return Whitelist.load(WHITELIST)


@pytest.fixture
def course():
    return base_course()


@pytest.fixture
def rules_of(whitelist):
    def run(source) -> set[str]:
        if isinstance(source, Backup):
            backup = source
        elif isinstance(source, dict):
            backup = Backup.from_files(source)
        else:
            backup = Backup.from_files(source.build_files())
        return {f.rule for f in validate(backup, whitelist, now=NOW)}
    return run
```

- [ ] **Step 3: Write the failing core tests**

`tests/test_core.py`:
```python
import pytest

import mbzcheck.checks  # noqa: F401  Registers all checks before REGISTRY is patched.
from builder import NOW
from mbzcheck import registry
from mbzcheck.backup import ArchiveError, Backup
from mbzcheck.validator import validate


def test_base_course_is_clean(course, rules_of):
    assert rules_of(course) == set()


@pytest.mark.parametrize("archive", ["tgz", "zip"])
def test_reads_tgz_and_zip(course, tmp_path, archive):
    backup = Backup.from_path(course.write(tmp_path / "kurs.mbz", archive=archive))
    assert backup.has("moodle_backup.xml") and backup.nested_root == ""


def test_nested_root_is_rebased(course, tmp_path):
    backup = Backup.from_path(course.write(tmp_path / "kurs.mbz", root="kurs/"))
    assert backup.nested_root == "kurs/" and backup.has("course/course.xml")


def test_rejects_non_archive(tmp_path):
    path = tmp_path / "kurs.mbz"
    path.write_text("kein Archiv")
    with pytest.raises(ArchiveError):
        Backup.from_path(path)


def test_missing_main_file_stops_early(whitelist):
    [finding] = validate(Backup.from_files({"notiz.txt": b""}), whitelist, now=NOW)
    assert finding.rule == "STR-01"


def test_crashing_check_becomes_error_finding(course, whitelist, monkeypatch):
    def boom(ctx):
        raise RuntimeError("kaputt")

    monkeypatch.setattr(registry, "REGISTRY", [("STR-02", boom)])
    [finding] = validate(Backup.from_files(course.build_files()), whitelist, now=NOW)
    assert (finding.rule, finding.severity) == ("STR-02", "error")
    assert "kaputt" in finding.detail
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_core.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'mbzcheck'`

- [ ] **Step 5: Implement the core**

`mbzcheck/__init__.py`:
```python
"""mbz-check: checks Moodle course backups (.mbz) for problems on mebis."""

__version__ = "0.1.0"
```

`mbzcheck/checks/__init__.py`:
```python
"""All rule checks; importing this package registers them."""
```

`mbzcheck/rules.py`:
```python
"""Catalogue of all rules: the single source of truth for validator, prompt and Skill."""

from __future__ import annotations

from dataclasses import dataclass

RULES_VERSION = "1"


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    group: str
    title: str
    fix: str


_RULES = [
    Rule("STR-01", "error", "Struktur", "Die Sicherungsdatei ist falsch gepackt.",
         "moodle_backup.xml muss direkt auf oberster Ebene des Archivs liegen, nicht in einem Unterordner. "
         "Als .tar.gz oder .zip packen und mit der Endung .mbz speichern."),
    Rule("STR-02", "error", "Struktur", "Eine XML-Datei ist fehlerhaft.",
         "Die genannte Datei ist kein gültiges XML (z. B. fehlendes schließendes Tag oder ein ungeschütztes & oder <). "
         "Datei korrigieren oder neu erzeugen lassen."),
    Rule("STR-03", "error", "Struktur", "Das ist keine Moodle-Kurssicherung.",
         "In moodle_backup.xml muss <type>course</type> und <format>moodle2</format> stehen. "
         "Am besten von einer echten mebis-Kurssicherung ausgehen."),
    Rule("STR-04", "error", "Struktur", "Inhaltsverzeichnis und Ordner passen nicht zusammen.",
         "Jede Aktivität und jeder Abschnitt aus moodle_backup.xml braucht einen eigenen Ordner mit allen Pflichtdateien "
         "– und jeder Ordner einen Eintrag in moodle_backup.xml."),
    Rule("STR-05", "error", "Struktur", "IDs passen nicht zusammen.",
         "Die ID im Ordnernamen, in module.xml bzw. section.xml und in moodle_backup.xml muss gleich sein. "
         "Die Liste <sequence> eines Abschnitts muss genau seine Aktivitäten enthalten."),
    Rule("STR-06", "error", "Struktur", "Dateiverweise sind unvollständig.",
         "Jede Datei in files.xml braucht ihren Inhalt unter files/<erste zwei Zeichen>/<contenthash>, "
         "und jede in inforef.xml genannte Datei-ID muss in files.xml stehen."),
    Rule("STR-07", "warning", "Struktur", "Die Sicherung enthält Nutzerdaten.",
         "Für einen neuen Kurs ohne Teilnehmende sichern (Einstellung „Nutzer/innen einbeziehen“ aus)."),
    Rule("STR-08", "warning", "Struktur", "Die Sicherung stammt aus einer neueren Moodle-Version als mebis.",
         "mebis läuft mit Moodle 5.2. Neuere Sicherungen lassen sich oft nur fehlerhaft wiederherstellen. "
         "Von einer mebis-Kurssicherung ausgehen."),
    Rule("WL-01", "error", "Plugins", "Diesen Aktivitätstyp gibt es in mebis nicht.",
         "Die Aktivität durch einen in mebis verfügbaren Aktivitätstyp ersetzen."),
    Rule("WL-02", "error", "Plugins", "Diesen Blocktyp gibt es in mebis nicht.",
         "Block entfernen – er würde beim Wiederherstellen ohne Hinweis weggelassen."),
    Rule("WL-03", "error", "Plugins", "Dieses Kursformat gibt es in mebis nicht.",
         "Ein in mebis verfügbares Kursformat eintragen, z. B. topics."),
    Rule("WL-04", "error", "Plugins", "Diesen Abgabe- oder Feedbacktyp gibt es in mebis nicht.",
         "In der Aufgabe nur verfügbare Abgabe- und Feedbacktypen aktivieren, z. B. onlinetext, file, comments oder aif."),
    Rule("WL-05", "error", "Plugins", "Diesen Voraussetzungstyp gibt es in mebis nicht.",
         "Nur verfügbare Voraussetzungen verwenden, z. B. completion, date, grade oder group."),
    Rule("WL-06", "warning", "Plugins", "Die Plugin-Version ist neuer als in mebis.",
         "Einstellungen aus neueren Versionen können beim Wiederherstellen verloren gehen. "
         "Die Aktivität nach dem Wiederherstellen prüfen."),
    Rule("WL-07", "error", "Plugins", "Diesen Fragetyp gibt es in mebis nicht.",
         "Die Frage in einen in mebis verfügbaren Fragetyp umwandeln."),
    Rule("ASG-01", "error", "Aufgabe", "Abgabe- oder Feedbacktyp ohne Eintrag „enabled“.",
         "Für jeden verwendeten Typ einen plugin_config-Eintrag mit name=enabled und value 1 oder 0 anlegen."),
    Rule("ASG-02", "error", "Aufgabe", "Bewertete Aufgabe ohne Eintrag in der Bewertungsübersicht.",
         "In grades.xml der Aufgabe einen grade_item mit itemmodule=assign und itemnumber=0 anlegen. "
         "Ohne ihn sehen Schülerinnen und Schüler weder Bewertung noch Feedback."),
    Rule("ASG-03", "warning", "Aufgabe", "Die Bewertung der Aufgabe ist verborgen.",
         "Schülerinnen und Schüler sehen Bewertung und Feedback erst, wenn die Bewertung sichtbar ist (grade_item hidden=0)."),
    Rule("ASG-04", "error", "Aufgabe", "KI-Feedback ohne Prompt oder ohne Einstellung „automatisch erzeugen“.",
         "Für assignfeedback/aif die plugin_config-Einträge prompt (nicht leer) und autogenerate (0 oder 1) anlegen."),
    Rule("ASG-05", "error", "Aufgabe", "KI-Feedback ohne Texteingabe oder Dateiabgabe.",
         "Texteingabe (onlinetext) oder Dateiabgabe (file) aktivieren – nur diese Abgaben liest das KI-Feedback."),
    Rule("ASG-06", "warning", "Aufgabe", "KI-Feedback mit Bewertungsworkflow: sichtbar erst nach Freigabe.",
         "Für sofortiges Feedback (Übungsmodus) markingworkflow=0 setzen. Mit Workflow muss die Lehrkraft "
         "jede Bewertung auf „Freigegeben“ setzen, sonst sehen Schülerinnen und Schüler nichts."),
    Rule("ASG-07", "warning", "Aufgabe", "KI-Feedback erst nach Klick auf „Abgabe einreichen“.",
         "Bei submissiondrafts=1 entsteht das Feedback erst nach dem endgültigen Einreichen. "
         "Für Feedback schon beim Speichern submissiondrafts=0 setzen."),
    Rule("ASG-08", "warning", "Aufgabe", "Rubrik-Übernahme ohne Bewertungsworkflow oder ohne Rubrik.",
         "applyrubricgrades wirkt nur mit markingworkflow=1 und einer Rubrik in grading.xml."),
    Rule("ASG-09", "warning", "Aufgabe", "Termine der Aufgabe sind widersprüchlich oder vergangen.",
         "Reihenfolge: Abgabebeginn ≤ Fälligkeit ≤ letzte Abgabemöglichkeit, Bewertungsfrist ≥ Fälligkeit. "
         "Termine in die Zukunft legen oder auf 0 (aus) setzen."),
    Rule("QB-01", "error", "Fragen", "Eine Zahlenantwort ist keine Zahl.",
         "Als Antwort nur die Zahl eintragen (Punkt als Dezimaltrenner); die Toleranz gehört in "
         "numerical_record/tolerance. Beispiel {1:NUMERICAL:=5:0}: Antwort 5, Toleranz 0. "
         "Sonst bricht die Bewertung ab, sobald Schülerinnen und Schüler antworten."),
    Rule("QB-02", "error", "Fragen", "Lückentext-Frage passt nicht zu ihren gespeicherten Lücken.",
         "Die gespeicherten Teilfragen müssen genau dem entsprechen, was Moodle aus dem Lückentext erzeugt. "
         "In mebis die Frage öffnen und ohne Änderung speichern – dann baut Moodle die Lücken neu."),
    Rule("QB-03", "error", "Fragen", "Ein Test verweist auf eine fehlende Frage.",
         "Jede Frage im Test braucht einen question_bank_entry mit dieser ID in questions.xml."),
    Rule("QB-04", "error", "Fragen", "Test mit Abschluss „Bestehensgrenze erreicht“, aber ohne gültige Bestehensgrenze.",
         "In grades.xml gradepass größer als 0 und höchstens grademax setzen."),
    Rule("AVL-01", "error", "Voraussetzungen", "Eine Voraussetzung ist kein gültiges JSON.",
         'Format: {"op":"&","c":[…],"showc":[…]}. Bei op & oder !| braucht es showc '
         "(ein true/false je Bedingung), sonst show."),
    Rule("AVL-02", "error", "Voraussetzungen", "Eine Voraussetzung verweist auf etwas, das nicht im Kurs ist.",
         "Aktivitäts-, Bewertungs-, Gruppen- und Gruppierungs-IDs müssen in der Sicherung vorhanden sein."),
    Rule("AVL-03", "error", "Voraussetzungen", "Voraussetzung „Aktivitätsabschluss“ ohne eingerichteten Abschluss.",
         "Bei der Zielaktivität die Abschlussverfolgung einschalten (completion 1 oder 2) "
         "und im Kurs enablecompletion=1 setzen."),
    Rule("AVL-04", "error", "Voraussetzungen", "Automatischer Abschluss ohne Bedingung.",
         "Bei completion=2 mindestens eine Bedingung setzen, z. B. completionview=1, completionsubmit=1 "
         "oder eine Bewertungsbedingung."),
    Rule("AVL-05", "warning", "Voraussetzungen", "Eine Voraussetzung kann nie erfüllt werden.",
         "Zum Beispiel liegt ein „bis“-Datum in der Vergangenheit oder eine Bewertungsbedingung "
         "bezieht sich auf eine Aktivität ohne Punkte. Bedingung anpassen."),
    Rule("BDG-01", "error", "Badges", "Ein Badge verweist auf eine Aktivität, die nicht im Kurs ist.",
         "Der Badge kann so nie verliehen werden. In den Badge-Kriterien die richtige Aktivität auswählen "
         "(in der Datei: Modul-ID einer vorhandenen Aktivität eintragen)."),
    Rule("BDG-02", "error", "Badges", "Die Badge-Aktivität hat keine passende Abschlussverfolgung.",
         "Die Zielaktivität braucht eine Abschlussverfolgung; bei „Bestehensgrenze erreicht“ zusätzlich "
         "eine Bestehensgrenze größer als 0."),
    Rule("BDG-03", "warning", "Badges", "Badges sind nach dem Wiederherstellen deaktiviert.",
         "Nach dem Wiederherstellen unter Kurs → Badges jeden Badge prüfen und „Zugriff aktivieren“ wählen."),
    Rule("BDG-04", "warning", "Badges", "Dieses Badge-Kriterium ist für Kurs-Badges in mebis nicht verfügbar.",
         "Nur Kriterien wie Aktivitätsabschluss, Kursabschluss, manuelle Vergabe oder andere Badges verwenden."),
]

RULES: dict[str, Rule] = {rule.id: rule for rule in _RULES}
```

`mbzcheck/findings.py`:
```python
"""A single rule violation found in a backup."""

from __future__ import annotations

from dataclasses import dataclass

from .rules import RULES


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    detail: str
    severity_override: str | None = None

    @property
    def severity(self) -> str:
        return self.severity_override or RULES[self.rule].severity
```

`mbzcheck/whitelist.py`:
```python
"""Plugins installed on mebis, exported by export_whitelist.php."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Whitelist:
    data: dict

    @classmethod
    def load(cls, path: str | Path) -> "Whitelist":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    @property
    def release(self) -> str:
        return self.data["release"]

    @property
    def generated(self) -> str:
        return self.data["generated"]

    @property
    def backup_version(self) -> int:
        return int(self.data["backup_version"])

    @property
    def course_badge_criteria(self) -> set[int]:
        return set(self.data["course_badge_criteria"])

    @property
    def course_badges_enabled(self) -> bool:
        return bool(self.data["course_badges_enabled"])

    def has(self, ptype: str, name: str) -> bool:
        plugin = self.data["plugins"].get(ptype, {}).get(name)
        return bool(plugin and plugin["enabled"])

    def version(self, ptype: str, name: str) -> int | None:
        plugin = self.data["plugins"].get(ptype, {}).get(name)
        return int(plugin["version"]) if plugin else None
```

`mbzcheck/backup.py`:
```python
"""Reads a Moodle course backup (.mbz) into memory and gives typed access to its XML files."""

from __future__ import annotations

import io
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

NULL = "$@NULL@$"
MAIN = "moodle_backup.xml"


class ArchiveError(Exception):
    """The file is not a readable tar.gz or zip archive."""


def text(element: ET.Element | None, path: str) -> str | None:
    """Text of a child element; None if element or child is missing or holds Moodle's NULL marker."""
    if element is None:
        return None
    value = element.findtext(path)
    if value is None or value == NULL:
        return None
    return value


def number(element: ET.Element | None, path: str, default: float = 0.0) -> float:
    value = text(element, path)
    try:
        return float(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Activity:
    moduleid: str
    sectionid: str
    modulename: str
    directory: str
    title: str

    @property
    def label(self) -> str:
        return f"{self.modulename} „{self.title}“ (ID {self.moduleid})"


@dataclass(frozen=True)
class Section:
    sectionid: str
    directory: str
    title: str


class Backup:
    def __init__(self, files: dict[str, bytes], nested_root: str = "") -> None:
        self.files = files
        self.nested_root = nested_root
        self.xml_errors: dict[str, str] = {}
        self._cache: dict[str, ET.Element | None] = {}

    @classmethod
    def from_path(cls, path: str | Path) -> "Backup":
        data = Path(path).read_bytes()
        if data[:2] == b"\x1f\x8b":
            try:
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                    files = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
            except (tarfile.TarError, OSError, EOFError) as error:
                raise ArchiveError(f"Das tar.gz-Archiv ist beschädigt: {error}") from error
        elif data[:4] == b"PK\x03\x04":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zipped:
                    files = {n: zipped.read(n) for n in zipped.namelist() if not n.endswith("/")}
            except (zipfile.BadZipFile, OSError) as error:
                raise ArchiveError(f"Das zip-Archiv ist beschädigt: {error}") from error
        else:
            raise ArchiveError("Die Datei ist weder ein .tar.gz- noch ein .zip-Archiv.")
        return cls.from_files(files)

    @classmethod
    def from_files(cls, files: dict[str, bytes]) -> "Backup":
        files = {name.removeprefix("./"): content for name, content in files.items()}
        if MAIN in files:
            return cls(files)
        candidates = sorted((n for n in files if n.endswith("/" + MAIN)), key=lambda n: n.count("/"))
        if not candidates:
            return cls(files)
        root = candidates[0][: -len(MAIN)]
        return cls({n[len(root):]: c for n, c in files.items() if n.startswith(root)}, nested_root=root)

    def has(self, name: str) -> bool:
        return name in self.files

    def xml(self, name: str) -> ET.Element | None:
        if name not in self._cache:
            root = None
            if name in self.files:
                try:
                    root = ET.fromstring(self.files[name])
                except ET.ParseError as error:
                    self.xml_errors[name] = str(error)
            self._cache[name] = root
        return self._cache[name]

    def main(self) -> ET.Element | None:
        return self.xml(MAIN)

    def course(self) -> ET.Element | None:
        return self.xml("course/course.xml")

    def activities(self) -> list[Activity]:
        main = self.main()
        if main is None:
            return []
        return [
            Activity(text(a, "moduleid") or "", text(a, "sectionid") or "", text(a, "modulename") or "",
                     text(a, "directory") or "", text(a, "title") or "")
            for a in main.iterfind("information/contents/activities/activity")
        ]

    def sections(self) -> list[Section]:
        main = self.main()
        if main is None:
            return []
        return [
            Section(text(s, "sectionid") or "", text(s, "directory") or "", text(s, "title") or "")
            for s in main.iterfind("information/contents/sections/section")
        ]

    def module(self, act: Activity) -> ET.Element | None:
        return self.xml(f"{act.directory}/module.xml")

    def instance(self, act: Activity) -> ET.Element | None:
        root = self.xml(f"{act.directory}/{act.modulename}.xml")
        return None if root is None else root.find(act.modulename)

    def grade_items(self, act: Activity) -> list[ET.Element]:
        root = self.xml(f"{act.directory}/grades.xml")
        return [] if root is None else root.findall("grade_items/grade_item")

    def main_grade_item(self, act: Activity) -> ET.Element | None:
        for item in self.grade_items(act):
            if (text(item, "itemtype") == "mod" and text(item, "itemmodule") == act.modulename
                    and text(item, "itemnumber") == "0"):
                return item
        return None
```

`mbzcheck/registry.py`:
```python
"""Registry of all checks and the context they run in."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .backup import Backup
from .findings import Finding
from .whitelist import Whitelist


@dataclass(frozen=True)
class Context:
    backup: Backup
    whitelist: Whitelist
    now: int


Check = Callable[[Context], Iterable[Finding]]
REGISTRY: list[tuple[str, Check]] = []


def check(rule_id: str) -> Callable[[Check], Check]:
    """Register a check; rule_id is blamed if the check itself fails."""
    def register(fn: Check) -> Check:
        REGISTRY.append((rule_id, fn))
        return fn
    return register
```

`mbzcheck/validator.py` (iterates `registry.REGISTRY` via the module attribute so tests can patch it):
```python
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
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `.venv/bin/pytest -q tests/test_core.py`
Expected: `7 passed`

- [ ] **Step 7: Update the spec**

In `docs/specs/2026-12-14-mbz-check-design.md`:
- Components table, row `rules.yml` → `mbzcheck/rules.py`: "Single source of truth for all rules: ID, severity, group, German title and fix hint. A Python module instead of YAML, because the validator must run with the standard library only."
- Location tree: replace `rules.yml` and `validate_mbz.py` lines with `validate_mbz.py` + `mbzcheck/` (package incl. `rules.py`); `build.py` description: "from `mbzcheck/rules.py`".
- Structure table: STR-03 becomes "E | `moodle_backup.xml`: `format=moodle2`, `type=course`." and add row "STR-08 | W | `backup_version` > `2026042000` (newer than production; restore only warns)."

- [ ] **Step 8: Commit**

```bash
git add .gitignore pytest.ini requirements-dev.txt mbzcheck tests docs/specs/2026-12-14-mbz-check-design.md
git commit -m "Add validator core and synthetic test course builder"
```

### Task 2: Structure rules STR-01 … STR-08

**Files:**
- Create: `mbzcheck/checks/structure.py`, `tests/test_structure.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Backup`, `text`, `MAIN` (Task 1), `check`, `Finding`, fixtures `course`, `rules_of`.
- Produces: checks registered for STR-01 … STR-08.

- [ ] **Step 1: Write the failing tests**

`tests/test_structure.py`:
```python
from mbzcheck.backup import Backup


def test_str01_nested_root(course, rules_of, tmp_path):
    assert rules_of(Backup.from_path(course.write(tmp_path / "kurs.mbz", root="kurs/"))) == {"STR-01"}


def test_str02_broken_xml(course, rules_of):
    files = course.build_files()
    files["activities/page_400/inforef.xml"] = b"<inforef>"
    assert rules_of(files) == {"STR-02"}


def test_str03_not_a_course_backup(course, rules_of):
    course.backup_type = "activity"
    assert rules_of(course) == {"STR-03"}


def test_str04_missing_required_file(course, rules_of):
    files = course.build_files()
    del files["activities/page_400/roles.xml"]
    assert rules_of(files) == {"STR-04"}


def test_str04_folder_not_listed(course, rules_of):
    files = course.build_files()
    files["activities/label_999/module.xml"] = b'<module id="999"></module>'
    assert rules_of(files) == {"STR-04"}


def test_str05_sequence_incomplete(course, rules_of):
    course.sequences[100] = "200,300"
    assert rules_of(course) == {"STR-05"}


def test_str05_module_id_differs(course, rules_of):
    files = course.build_files()
    name = "activities/page_400/module.xml"
    files[name] = files[name].replace(b'<module id="400"', b'<module id="401"')
    assert rules_of(files) == {"STR-05"}


def test_str06_missing_file_content(course, rules_of):
    course.files_xml = '<file id="1"><contenthash>abcdef</contenthash><filename>bild.png</filename></file>'
    assert rules_of(course) == {"STR-06"}


def test_str06_inforef_unknown_file(course, rules_of):
    files = course.build_files()
    files["activities/page_400/inforef.xml"] = b"<inforef><fileref><file><id>77</id></file></fileref></inforef>"
    assert rules_of(files) == {"STR-06"}


def test_str07_user_data(course, rules_of):
    course.users = 1
    assert rules_of(course) == {"STR-07"}


def test_str08_newer_backup_version(course, rules_of):
    course.backup_version = 2027042000
    assert rules_of(course) == {"STR-08"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_structure.py`
Expected: FAIL – every assertion gets `set()` because no structure check exists yet.

- [ ] **Step 3: Implement the structure checks**

`mbzcheck/checks/structure.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – add after the docstring:
```python
from . import structure  # noqa: F401
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `18 passed`

- [ ] **Step 5: Commit**

```bash
git add mbzcheck/checks tests/test_structure.py
git commit -m "Add structure rules STR-01 to STR-08"
```

---

### Task 3: Assignment and AI Feedback rules ASG-01 … ASG-09

**Files:**
- Create: `mbzcheck/checks/assign.py`, `tests/test_assign.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Backup.activities/instance/main_grade_item/xml`, `text`, `number`, `check`, `Finding`; builder `set_config`, `NOW`.
- Produces: `assign_config(instance) -> dict[tuple[str, str, str], str]` and `assignments(ctx) -> Iterator[tuple[Activity, Element, dict]]` (used by Task 7), checks ASG-01 … ASG-09.

- [ ] **Step 1: Write the failing tests**

`tests/test_assign.py`:
```python
from builder import NOW, set_config


def test_asg01_enabled_entry_missing(course, rules_of):
    set_config(course.activity(200), "assignfeedback", "aif", "enabled", None)
    assert rules_of(course) == {"ASG-01"}


def test_asg02_graded_without_grade_item(course, rules_of):
    course.activity(200).grade_items = []
    assert rules_of(course) == {"ASG-02"}


def test_asg02_ungraded_needs_no_grade_item(course, rules_of):
    course.activity(200).plugin["grade"] = 0
    course.activity(200).grade_items = []
    assert rules_of(course) == set()


def test_asg03_hidden_grade(course, rules_of):
    course.activity(200).grade_items[0]["hidden"] = 1
    assert rules_of(course) == {"ASG-03"}


def test_asg04_aif_without_prompt(course, rules_of):
    set_config(course.activity(200), "assignfeedback", "aif", "prompt", None)
    assert rules_of(course) == {"ASG-04"}


def test_asg05_aif_without_text_or_file(course, rules_of):
    set_config(course.activity(200), "assignsubmission", "onlinetext", "enabled", "0")
    assert rules_of(course) == {"ASG-05"}


def test_asg06_aif_with_marking_workflow(course, rules_of):
    course.activity(200).plugin["markingworkflow"] = 1
    assert rules_of(course) == {"ASG-06"}


def test_asg07_aif_with_submission_drafts(course, rules_of):
    course.activity(200).plugin["submissiondrafts"] = 1
    assert rules_of(course) == {"ASG-07"}


def test_asg08_rubric_without_workflow(course, rules_of):
    set_config(course.activity(200), "assignfeedback", "aif", "applyrubricgrades", "1")
    assert rules_of(course) == {"ASG-08"}


def test_asg09_due_date_in_past(course, rules_of):
    course.activity(200).plugin["duedate"] = NOW - 100
    assert rules_of(course) == {"ASG-09"}


def test_asg09_start_after_due(course, rules_of):
    course.activity(200).plugin["allowsubmissionsfromdate"] = NOW + 200
    course.activity(200).plugin["duedate"] = NOW + 100
    assert rules_of(course) == {"ASG-09"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_assign.py`
Expected: FAIL – 10 tests get `set()`; `test_asg02_ungraded_needs_no_grade_item` passes.

- [ ] **Step 3: Implement the assignment checks**

`mbzcheck/checks/assign.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – add:
```python
from . import assign  # noqa: F401
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `29 passed`

- [ ] **Step 5: Commit**

```bash
git add mbzcheck/checks tests/test_assign.py
git commit -m "Add assignment and AI Feedback rules ASG-01 to ASG-09"
```

---

### Task 4: Cloze parser and question rules QB-01 … QB-04

**Files:**
- Create: `mbzcheck/cloze.py`, `mbzcheck/checks/questions.py`, `tests/test_cloze.py`, `tests/test_questions.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Backup.xml/activities/instance/module/main_grade_item`, `text`, `number`, `check`, `Finding`; builder `entry`, `question`, `numerical`, `multichoice`, `multianswer`.
- Produces: `mbzcheck.cloze.parse_gap(text) -> Gap | None` with `Gap(qtype: str, answers: list[GapAnswer])`, `GapAnswer(fraction: float, answer: str, tolerance: str | None)`; `checks.questions.iter_questions(backup) -> Iterator[Element]` (used by Task 7); checks QB-01 … QB-04.

Reference (Moodle 5.2): `question/type/multianswer/questiontype.php`, constants `ANSWER_REGEX`, `ANSWER_ALTERNATIVE_REGEX`, `NUMERICAL_ALTERNATIVE_REGEX` and function `qtype_multianswer_extract_question()`; numerical answers are stored as PHP floats or `*` (`qtype_numerical::save_question_options()` → `apply_unit()`), and `qtype_numerical_answer::get_tolerance_interval()` calls `abs()` on the stored text (TypeError on PHP 8.3 for `5:0`).

- [ ] **Step 1: Write the failing tests**

`tests/test_cloze.py`:
```python
from mbzcheck.cloze import parse_gap


def answers(gap):
    return [(a.fraction, a.answer, a.tolerance) for a in gap.answers]


def test_numerical_with_tolerance():
    gap = parse_gap("{1:NUMERICAL:=5:0#Richtig!~%0%1:0.5#Achte auf das Vorzeichen}")
    assert gap.qtype == "numerical"
    assert answers(gap) == [(1.0, "5", "0"), (0.0, "1", "0.5")]


def test_numerical_short_type_and_comma():
    assert answers(parse_gap("{1:NM:=-7,5}")) == [(1.0, "-7,5", "0")]


def test_shortanswer_with_catch_all():
    gap = parse_gap("{1:SA:=Owl#Well done!~*#Wrong}")
    assert gap.qtype == "shortanswer"
    assert answers(gap) == [(1.0, "Owl", None), (0.0, "*", None)]


def test_multichoice_percent_fraction():
    gap = parse_gap("{2:MCS:%50%Halb~=Ganz~Nichts}")
    assert gap.qtype == "multichoice"
    assert answers(gap) == [(0.5, "Halb", None), (1.0, "Ganz", None), (0.0, "Nichts", None)]


def test_multiresponse_normalises_fractions():
    assert answers(parse_gap("{1:MR:=A~=B~C}")) == [(0.5, "A", None), (0.5, "B", None), (-0.5, "C", None)]


def test_escaped_brace_and_entities():
    assert answers(parse_gap(r"{1:SA:=a\}b &amp; c}"))[0][1] == "a}b & c"


def test_text_without_gap():
    assert parse_gap("kein Lückentext") is None
```

`tests/test_questions.py`:
```python
from builder import entry, multianswer, multichoice, numerical, question


def test_qb01_standalone_numerical_with_tolerance_syntax(course, rules_of):
    course.questions[0] = entry(500, question(5000, "numerical", "<p>2 + 3?</p>",
                                              numerical(5000, [("5:0", 1, "0")])))
    assert rules_of(course) == {"QB-01"}


def test_qb01_catch_all_answer_is_fine(course, rules_of):
    course.questions[0] = entry(500, question(5000, "numerical", "<p>2 + 3?</p>",
                                              numerical(5000, [("5", 1, "0"), ("*", 0, "0")])))
    assert rules_of(course) == set()


def test_cloze_numerical_gap_with_tolerance_syntax(course, rules_of):
    """Regression: Mathe_7_Kurs_V5.mbz stored {1:NUMERICAL:=5:0} as answer "5:0"."""
    course.questions[2] = entry(502, question(5002, "numerical", "{1:NUMERICAL:=5:0#Richtig}",
                                              numerical(5002, [("5:0", 1, "0")]), parent=5001))
    assert rules_of(course) == {"QB-01", "QB-02"}


def test_qb02_cloze_fraction_differs(course, rules_of):
    course.questions[3] = entry(503, question(5003, "multichoice", "{1:MULTICHOICE:=Berlin#Richtig~Paris#Falsch}",
                                              multichoice(5003, [("Berlin", 0), ("Paris", 1)]), parent=5001))
    assert rules_of(course) == {"QB-02"}


def test_qb02_placeholder_count_differs(course, rules_of):
    course.questions[1] = entry(501, question(5001, "multianswer", "<p>2 + 3 = {#1}</p>",
                                              multianswer(5001, [5002, 5003])))
    assert rules_of(course) == {"QB-02"}


def test_qb03_quiz_slot_without_question(course, rules_of):
    course.activity(300).slots.append(999)
    assert rules_of(course) == {"QB-03"}


def test_qb04_pass_grade_required_but_zero(course, rules_of):
    course.activity(300).grade_items[0]["gradepass"] = "0.00000"
    assert rules_of(course) == {"QB-04"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_cloze.py tests/test_questions.py`
Expected: FAIL – `test_cloze.py` with `ModuleNotFoundError: No module named 'mbzcheck.cloze'`; question tests get `set()` (except `test_qb01_catch_all_answer_is_fine`).

- [ ] **Step 3: Implement the Cloze parser**

`mbzcheck/cloze.py`:
```python
"""Port of qtype_multianswer_extract_question() (Moodle 5.2) for a single Cloze gap {n:TYPE:…}."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

FRACTION = r"=|%(-?[0-9]+(?:[.,][0-9]*)?)%"
ANSWER = r".+?(?<!\\)(?=[~}]|(?<!&)#|$)"
FEEDBACK = r".*?(?<!\\)(?=[~}]|$)"
ALTERNATIVE = f"({FRACTION})?({ANSWER})(#({FEEDBACK}))?"
NUMBER = r"-?(([0-9]+[.,]?[0-9]*|[.,][0-9]+)([eE][-+]?[0-9]+)?)"
TYPE_DEF = (
    r"(NUMERICAL|NM)|(MULTICHOICE|MC)|(MULTICHOICE_V|MCV)|(MULTICHOICE_H|MCH)|"
    r"(SHORTANSWER|SA|MW)|(SHORTANSWER_C|SAC|MWC)|"
    r"(MULTICHOICE_S|MCS)|(MULTICHOICE_VS|MCVS)|(MULTICHOICE_HS|MCHS)|"
    r"(MULTIRESPONSE|MR)|(MULTIRESPONSE_H|MRH)|(MULTIRESPONSE_S|MRS)|(MULTIRESPONSE_HS|MRHS)"
)
GAP_RE = re.compile(r"\{([0-9]*):(" + TYPE_DEF + r"):(" + ALTERNATIVE + "(~" + ALTERNATIVE + r")*)\}", re.S)
ALTERNATIVE_RE = re.compile("~?" + ALTERNATIVE, re.S)
NUMERICAL_RE = re.compile(f"^({NUMBER})(:{NUMBER})?$", re.S)

# Group numbers as in Moodle's ANSWER_REGEX_* and NUMERICAL_* constants.
NUMERICAL_GROUP = 3
SHORTANSWER_GROUPS = (7, 8)
MULTICHOICE_GROUPS = (4, 5, 6, 9, 10, 11)
MULTIRESPONSE_GROUPS = (12, 13, 14, 15)
ALTERNATIVES_GROUP = 16
CORRECT_ANSWER_GROUP = 1
TOLERANCE_GROUP = 6


@dataclass(frozen=True)
class GapAnswer:
    fraction: float
    answer: str
    tolerance: str | None


@dataclass(frozen=True)
class Gap:
    qtype: str
    answers: list[GapAnswer]


def parse_gap(text: str) -> Gap | None:
    gap = GAP_RE.search(text)
    if gap is None:
        return None
    single = True
    if gap.group(NUMERICAL_GROUP):
        qtype = "numerical"
    elif any(gap.group(g) for g in SHORTANSWER_GROUPS):
        qtype = "shortanswer"
    elif any(gap.group(g) for g in MULTICHOICE_GROUPS):
        qtype = "multichoice"
    else:
        qtype, single = "multichoice", False
    answers: list[GapAnswer] = []
    has_specific_fraction = False
    rest = gap.group(ALTERNATIVES_GROUP)
    while (alternative := ALTERNATIVE_RE.search(rest)) is not None:
        if alternative.group(1) == "=":
            fraction = 1.0
        elif alternative.group(2):
            fraction = 0.01 * float(alternative.group(2).replace(",", "."))
            has_specific_fraction = True
        else:
            fraction = 0.0
        raw = alternative.group(3)
        numeric = NUMERICAL_RE.search(raw) if qtype == "numerical" else None
        if numeric:
            answers.append(GapAnswer(fraction, numeric.group(CORRECT_ANSWER_GROUP),
                                     numeric.group(TOLERANCE_GROUP) or "0"))
        else:
            answer = html.unescape(raw).replace("\\}", "}").replace("\\#", "#")
            answers.append(GapAnswer(fraction, answer, None))
        rest = rest[alternative.end():]
    if not single:
        total = sum(a.fraction for a in answers if a.fraction > 0)
        if total:
            answers = [
                GapAnswer(a.fraction / total if a.fraction > 0
                          else (a.fraction if has_specific_fraction else -1.0 / total), a.answer, a.tolerance)
                for a in answers
            ]
    return Gap(qtype, answers)
```

- [ ] **Step 4: Implement the question checks**

`mbzcheck/checks/questions.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – add:
```python
from . import questions  # noqa: F401
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `43 passed`

- [ ] **Step 6: Commit**

```bash
git add mbzcheck/cloze.py mbzcheck/checks tests/test_cloze.py tests/test_questions.py
git commit -m "Add Cloze parser and question rules QB-01 to QB-04"
```

---

### Task 5: Restriction and completion rules AVL-01 … AVL-05

**Files:**
- Create: `mbzcheck/checks/availability.py`, `tests/test_availability.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Backup`, `text`, `NULL`, `check`, `Finding`; builder `NOW`.
- Produces: `parsed_trees(backup) -> Iterator[tuple[str, dict]]` and `iter_leaves(tree, negated=False) -> Iterator[tuple[dict, bool]]` (used by Task 7), checks AVL-01 … AVL-05.

Reference (Moodle 5.2): `availability/classes/tree.php` – root with `op` `&` or `!|` needs `showc` (one bool per child), with `|` or `!&` needs `show`; `cm: -1` means "previous activity".

- [ ] **Step 1: Write the failing tests**

`tests/test_availability.py`:
```python
import json

from builder import NOW


def restrict(course, tree):
    course.activity(400).module["availability"] = json.dumps(tree)


def test_avl01_not_json(course, rules_of):
    course.activity(400).module["availability"] = "{kaputt"
    assert rules_of(course) == {"AVL-01"}


def test_avl01_missing_showc(course, rules_of):
    restrict(course, {"op": "&", "c": [{"type": "completion", "cm": 300, "e": 1}]})
    assert rules_of(course) == {"AVL-01"}


def test_avl02_unknown_activity(course, rules_of):
    restrict(course, {"op": "&", "showc": [True], "c": [{"type": "completion", "cm": 999, "e": 1}]})
    assert rules_of(course) == {"AVL-02"}


def test_avl03_target_without_completion(course, rules_of):
    course.activity(300).module["completion"] = 0
    assert rules_of(course) == {"AVL-03"}


def test_avl03_course_completion_off(course, rules_of):
    course.enablecompletion = 0
    assert rules_of(course) == {"AVL-03"}


def test_avl04_automatic_completion_without_criterion(course, rules_of):
    course.activity(400).module["completionview"] = 0
    assert rules_of(course) == {"AVL-04"}


def test_avl05_until_date_in_past(course, rules_of):
    restrict(course, {"op": "&", "showc": [True], "c": [{"type": "date", "d": "<", "t": NOW - 10}]})
    assert rules_of(course) == {"AVL-05"}


def test_avl05_negated_until_date_is_fine(course, rules_of):
    restrict(course, {"op": "!&", "show": True, "c": [{"type": "date", "d": "<", "t": NOW - 10}]})
    assert rules_of(course) == set()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_availability.py`
Expected: FAIL – 7 tests get `set()`; `test_avl05_negated_until_date_is_fine` passes.

- [ ] **Step 3: Implement the availability checks**

`mbzcheck/checks/availability.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – add:
```python
from . import availability  # noqa: F401
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `51 passed`

- [ ] **Step 5: Commit**

```bash
git add mbzcheck/checks tests/test_availability.py
git commit -m "Add restriction and completion rules AVL-01 to AVL-05"
```

---

### Task 6: Badge rules BDG-01 … BDG-04

**Files:**
- Create: `mbzcheck/checks/badges.py`, `tests/test_badges.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Backup.xml/activities/module/main_grade_item`, `text`, `number`, `Whitelist.course_badge_criteria/course_badges_enabled`, `check`, `Finding`; builder `badge`, `activity_badge`.
- Produces: checks BDG-01 … BDG-04.

Reference (Moodle 5.2): `award_criteria_activity::review()` (missing module is never complete), `restore_badges_structure_step::process_parameter()` (`get_mappingid('course_module', …)` → `false` for modules not in the backup), `process_badge()` (always `BADGE_STATUS_INACTIVE`), `badge::get_accepted_criteria()` for course badges.

- [ ] **Step 1: Write the failing tests**

`tests/test_badges.py`:
```python
from builder import activity_badge, badge


def test_valid_badge_only_warns_about_activation(course, rules_of):
    course.badges = [activity_badge(1, 300)]
    assert rules_of(course) == {"BDG-03"}


def test_bdg01_badge_on_missing_activity(course, rules_of):
    """Regression: EAT course backup, badges pointing to deleted Sprint 4 activities."""
    course.badges = [activity_badge(1, 300, 999)]
    assert rules_of(course) == {"BDG-01", "BDG-03"}


def test_bdg02_target_without_completion(course, rules_of):
    course.badges = [activity_badge(1, 200)]
    assert rules_of(course) == {"BDG-02", "BDG-03"}


def test_bdg02_pass_grade_without_gradepass(course, rules_of):
    course.badges = [activity_badge(1, 300)]
    course.activity(300).grade_items[0]["gradepass"] = "0.00000"
    assert rules_of(course) == {"BDG-02", "BDG-03", "QB-04"}


def test_bdg04_profile_criterion_on_course_badge(course, rules_of):
    course.badges = [badge(1, [(6, [("field_city", "München")])])]
    assert rules_of(course) == {"BDG-03", "BDG-04"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_badges.py`
Expected: FAIL – all 5 tests miss the BDG rules (`test_bdg02_pass_grade_without_gradepass` gets `{"QB-04"}`).

- [ ] **Step 3: Implement the badge checks**

`mbzcheck/checks/badges.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – add:
```python
from . import badges  # noqa: F401
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `56 passed`

- [ ] **Step 5: Commit**

```bash
git add mbzcheck/checks tests/test_badges.py
git commit -m "Add badge rules BDG-01 to BDG-04"
```

---

### Task 7: Plugin whitelist rules WL-01 … WL-07

**Files:**
- Create: `mbzcheck/checks/plugins.py`, `tests/test_plugins.py`
- Modify: `mbzcheck/checks/__init__.py`

**Interfaces:**
- Consumes: `Whitelist.has/version`, `assignments()` (Task 3), `iter_questions()` (Task 4), `parsed_trees()`/`iter_leaves()` (Task 5), builder `Activity`, `set_config`, `entry`, `question`.
- Produces: checks WL-01 … WL-07.

Block files live at `course/blocks/<name>_<id>/block.xml` and `activities/<mod>_<id>/blocks/<name>_<id>/block.xml`; root `<block id contextid version>` with child `<blockname>` (`backup_block_instance_structure_step`).

- [ ] **Step 1: Write the failing tests**

`tests/test_plugins.py`:
```python
import json

from builder import Activity, entry, question, set_config


def test_wl01_unknown_activity_type(course, rules_of):
    course.add(Activity("board", 600, plugin={"name": "Pinnwand"}))
    assert rules_of(course) == {"WL-01"}


def test_wl02_unknown_block(course, rules_of):
    files = course.build_files()
    files["course/blocks/fancy_5/block.xml"] = (
        b'<block id="5" contextid="9" version="2026042000"><blockname>fancy</blockname></block>')
    assert rules_of(files) == {"WL-02"}


def test_wl03_unknown_course_format(course, rules_of):
    course.format = "tiles"
    assert rules_of(course) == {"WL-03"}


def test_wl04_unknown_submission_type(course, rules_of):
    set_config(course.activity(200), "assignsubmission", "mbsaudio", "enabled", "1")
    assert rules_of(course) == {"WL-04"}


def test_wl05_unknown_condition_type(course, rules_of):
    course.activity(400).module["availability"] = json.dumps(
        {"op": "&", "showc": [True], "c": [{"type": "profile", "sf": "city", "op": "isequalto", "v": "X"}]})
    assert rules_of(course) == {"WL-05"}


def test_wl06_newer_module_version(course, rules_of):
    course.activity(400).version = 2099010100
    assert rules_of(course) == {"WL-06"}


def test_wl07_unknown_question_type(course, rules_of):
    course.questions.append(entry(504, question(5004, "ordering", "<p>Ordne</p>", "")))
    assert rules_of(course) == {"WL-07"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_plugins.py`
Expected: FAIL – all 7 tests get `set()`.

- [ ] **Step 3: Implement the whitelist checks**

`mbzcheck/checks/plugins.py`:
```python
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
```

`mbzcheck/checks/__init__.py` – final content:
```python
"""All rule checks; importing this package registers them."""

from . import structure  # noqa: F401
from . import assign  # noqa: F401
from . import questions  # noqa: F401
from . import availability  # noqa: F401
from . import badges  # noqa: F401
from . import plugins  # noqa: F401
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `63 passed`

- [ ] **Step 5: Commit**

```bash
git add mbzcheck/checks tests/test_plugins.py
git commit -m "Add plugin whitelist rules WL-01 to WL-07"
```

---

### Task 8: German report, CLI and `validate_mbz.py`

**Files:**
- Create: `mbzcheck/report.py`, `mbzcheck/cli.py`, `validate_mbz.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `validate()`, `Backup.from_path`, `ArchiveError`, `Whitelist.load`, `RULES`, `RULES_VERSION`, `__version__`.
- Produces: `report.to_text(findings, *, filename, whitelist) -> str`, `report.to_json(findings, *, filename, whitelist) -> str`, `cli.main(argv: list[str] | None = None) -> int`; command `python3 validate_mbz.py <datei.mbz> [--json] [--whitelist PATH]`. Default whitelist: `whitelist.json` next to `validate_mbz.py`.

- [ ] **Step 1: Write the failing tests**

`tests/test_cli.py`:
```python
import json

from builder import WHITELIST
from mbzcheck.cli import main


def run(path, *extra):
    return main([str(path), "--whitelist", str(WHITELIST), *extra])


def test_clean_file_exit_0(course, tmp_path, capsys):
    assert run(course.write(tmp_path / "kurs.mbz")) == 0
    assert "Ergebnis: keine Fehler gefunden." in capsys.readouterr().out


def test_errors_exit_1_with_german_report(course, tmp_path, capsys):
    course.activity(200).grade_items = []
    assert run(course.write(tmp_path / "kurs.mbz")) == 1
    out = capsys.readouterr().out
    assert "FEHLER (1)" in out and "[ASG-02]" in out
    assert "Ergebnis: 1 Fehler, 0 Warnungen." in out


def test_json_output_with_warning_exit_0(course, tmp_path, capsys):
    course.users = 1
    assert run(course.write(tmp_path / "kurs.mbz"), "--json") == 0
    data = json.loads(capsys.readouterr().out)
    assert [(f["rule"], f["severity"]) for f in data["findings"]] == [("STR-07", "warning")]
    assert data["platform"].startswith("5.2.6")


def test_unreadable_file_exit_2(tmp_path, capsys):
    path = tmp_path / "kurs.mbz"
    path.write_text("kein Archiv")
    assert run(path) == 2
    assert "nicht lesbar" in capsys.readouterr().err
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_cli.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'mbzcheck.cli'`

- [ ] **Step 3: Implement report, CLI and entry point**

`mbzcheck/report.py`:
```python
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
```

`mbzcheck/cli.py`:
```python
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
```

`validate_mbz.py`:
```python
#!/usr/bin/env python3
"""Prüft eine Moodle-Kurssicherung (.mbz) auf Probleme in mebis. Aufruf: python3 validate_mbz.py kurs.mbz"""

import sys

from mbzcheck.cli import main

if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `67 passed`

- [ ] **Step 5: Smoke-test the entry point**

Run: `cd ~/mbz-check && .venv/bin/python -c "import sys; sys.path[:0]=['.', 'tests']; from builder import base_course; base_course().write(__import__('pathlib').Path('/tmp/mbzcheck-smoke.mbz'))" && python3 validate_mbz.py /tmp/mbzcheck-smoke.mbz --whitelist tests/data/whitelist.json; echo "exit=$?"; rm /tmp/mbzcheck-smoke.mbz`
Expected: report header `mbz-check 0.1.0 · Regeln v1 · mebis: Moodle 5.2.6 …`, `Ergebnis: keine Fehler gefunden.`, `exit=0` (system `python3`, no venv: proves stdlib-only).

- [ ] **Step 6: Commit**

```bash
git add mbzcheck/report.py mbzcheck/cli.py validate_mbz.py tests/test_cli.py
git commit -m "Add German report, JSON output and command line"
```

---

### Task 9: Whitelist export from Moodle 5.2 and acceptance run on the sample files

**Files:**
- Create: `export_whitelist.php`, `whitelist.json` (generated)

**Interfaces:**
- Consumes: Moodle 5.2.6 in `~/docker_mbsmoodle_dev_502` (`core_plugin_manager`, `backup::VERSION`, `\core_competency\api::is_enabled()`, `$CFG->enablebadges`, `$CFG->badges_allowcoursebadges`).
- Produces: `whitelist.json` in the format of `tests/data/whitelist.json` (Task 1).

Prerequisite: the user has started the 5.2 environment (`cd ~/docker_mbsmoodle_dev_502 && bindev/start.sh`). If `service "webserver" is not running`, stop and ask the user – never start it yourself (skill `moodle-dev-scripts` §4).

- [ ] **Step 1: Write the export script**

`export_whitelist.php`:
```php
<?php
// This file is part of Moodle - http://moodle.org/
//
// Moodle is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// Moodle is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with Moodle.  If not, see <http://www.gnu.org/licenses/>.

/**
 * Exports the plugins installed on this Moodle site as whitelist.json for mbz-check.
 *
 * Usage (inside the webserver container): php export_whitelist.php --output=/tmp/whitelist.json
 *
 * @copyright  2026 ISB Bayern
 * @author     Tobias Garske
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

define('CLI_SCRIPT', true);

require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/badgeslib.php');
require_once($CFG->dirroot . '/backup/util/includes/backup_includes.php');

[$options] = cli_get_params(['output' => '', 'help' => false], ['h' => 'help']);
if ($options['help'] || $options['output'] === '') {
    cli_writeln('Usage: php export_whitelist.php --output=/path/to/whitelist.json');
    exit($options['help'] ? 0 : 1);
}

$types = ['mod', 'block', 'format', 'qtype', 'assignsubmission', 'assignfeedback', 'availability'];
$plugins = [];
foreach ($types as $type) {
    $plugins[$type] = [];
    foreach (core_plugin_manager::instance()->get_plugins_of_type($type) as $name => $info) {
        $plugins[$type][$name] = [
            'version' => (int) $info->versiondb,
            // Null means the plugin type cannot be disabled.
            'enabled' => $info->is_enabled() !== false,
            'standard' => $info->is_standard(),
        ];
    }
    ksort($plugins[$type]);
}

// Same list as badge::get_accepted_criteria() for BADGE_TYPE_COURSE.
$criteria = [
    BADGE_CRITERIA_TYPE_OVERALL,
    BADGE_CRITERIA_TYPE_ACTIVITY,
    BADGE_CRITERIA_TYPE_MANUAL,
    BADGE_CRITERIA_TYPE_COURSE,
    BADGE_CRITERIA_TYPE_BADGE,
];
if (\core_competency\api::is_enabled()) {
    $criteria[] = BADGE_CRITERIA_TYPE_COMPETENCY;
}

$whitelist = [
    'generated' => \core\di::get(\core\clock::class)->now()->format(DATE_ATOM),
    'release' => $CFG->release,
    'backup_version' => (int) backup::VERSION,
    'course_badges_enabled' => !empty($CFG->enablebadges) && !empty($CFG->badges_allowcoursebadges),
    'course_badge_criteria' => $criteria,
    'plugins' => $plugins,
];
file_put_contents($options['output'], json_encode($whitelist, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . "\n");
cli_writeln("Wrote {$options['output']}: Moodle {$CFG->release}, " . count($plugins['mod']) . ' activity types.');
```

- [ ] **Step 2: Export from dev_502**

Run (each line separately, from `~/docker_mbsmoodle_dev_502`):
```bash
bin/moodle-docker-compose cp ~/mbz-check/export_whitelist.php webserver:/tmp/export_whitelist.php
bin/moodle-docker-compose exec webserver php /tmp/export_whitelist.php --output=/tmp/whitelist.json --preset=/var/www/html/mbsconfig/tool_easyconfig/config/config.xml
bin/moodle-docker-compose cp webserver:/tmp/whitelist.json ~/mbz-check/whitelist.json
bin/moodle-docker-compose exec webserver rm /tmp/export_whitelist.php /tmp/whitelist.json
```
Expected: `Wrote /tmp/whitelist.json: Moodle 5.2.6 (Build: …), 40 activity types.` (count = installed `mod` plugins incl. `qbank`).

- [ ] **Step 3: Verify the export**

Run: `cd ~/mbz-check && python3 -c "import json; w=json.load(open('whitelist.json')); print(w['release'], w['backup_version'], w['course_badge_criteria']); print(sorted(n for n,p in w['plugins']['mod'].items() if p['enabled'])); print('aif' in w['plugins']['assignfeedback'], 'tiles' in w['plugins']['format'])"`
Expected: `5.2.6 (Build: …) 2026042000 [0, 1, 2, 4, 7, …]`, a mod list containing `aichat`, `board`, `learningmap`, `unilabel`, and `True True`. If a mebis-only plugin is reported `enabled: false`, compare with production config before accepting the file (dev may differ).

- [ ] **Step 4: Acceptance run on the two sample files (not committed)**

Run:
```bash
cd ~/mbz-check
python3 validate_mbz.py "/home/tobi/.vscode-server/data/agentSessionData/90078ae3-67cb-4603-ae73-4645a968b7bb/attachments/6f1f68ea-ce4c-4703-af08-1af9a309a77f/Mathe_7_Kurs_V5.mbz"; echo "exit=$?"
python3 validate_mbz.py "/home/tobi/.vscode-server/data/agentSessionData/90078ae3-67cb-4603-ae73-4645a968b7bb/attachments/1b2b304d-45ad-4f0c-8723-d99ba3743b80/Sicherung-moodle2-course-2785853-2026-EAT311-EAT211-3Space2-V2.0-20261204-1816-nu.mbz"; echo "exit=$?"
```
Expected:
- Mathe: 10 × QB-01 and 10 × QB-02 – 9 numerical gaps with 10 answers in questions 70003–70005, 70039–70041, 70052–70054 (Cloze parents 70002, 70038, 70051); gap 70005 has two answers (`-7:0`, `1:0`). `exit=1`.
- EAT: 2 × BDG-01 (modules `104513285`, `104513327`), 1 × BDG-03, `exit=1`.

> Implementation note: the first run also reported STR-05 for a hidden page missing from its section's `sequence`. Restore ignores `sequence` (it appends modules in `moodle_backup.xml` order), so the sequence comparison was removed from STR-05 and its test inverted. The remaining 2 × ASG-03 (hidden grades of archived assignments) and 4 × AVL-05 (expired reminder labels) are correct warnings.

Every other finding must be investigated: either a real problem in the file (note it for the user) or a false positive. For each false positive add a failing test to the matching `tests/test_*.py` reproducing the XML pattern with the builder, fix the check, and rerun `.venv/bin/pytest -q` until green.

- [ ] **Step 5: Commit**

```bash
git add export_whitelist.php whitelist.json
git commit -m "Add whitelist export and mebis 5.2 whitelist"
```
If Step 4 changed checks or tests, commit those separately first: `git add mbzcheck tests && git commit -m "Fix false positives found on real course backups"`.

- [ ] **Step 6: Push**

Run: `git push`
Expected: `main -> main` on `https://github.com/TobiGa/mbz-check.git`.
