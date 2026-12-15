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
