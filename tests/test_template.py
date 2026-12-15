import re
from pathlib import Path

import pytest

from builder import NOW
from mbzcheck.backup import Backup
from mbzcheck.validator import validate
from mbzcheck.whitelist import Whitelist

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def template_files() -> dict[str, bytes]:
    return dict(Backup.from_path(ROOT / "template.mbz").files)


def rules(files: dict[str, bytes]) -> set[str]:
    whitelist = Whitelist.load(ROOT / "whitelist.json")
    return {f.rule for f in validate(Backup.from_files(files), whitelist, now=NOW)}


def test_template_passes(template_files):
    assert rules(template_files) == {"BDG-03"}


def test_template_cloze_answer_with_tolerance_syntax(template_files):
    """Regression Mathe_7_Kurs_V5.mbz: the AI stored the gap {1:NUMERICAL:=5:0} as answer "5:0"."""
    xml = template_files["questions.xml"]
    gap = re.search(rb"\{1:NUMERICAL:=5:0#Richtig!\}</questiontext>.*?<answertext>5</answertext>", xml, re.S)
    broken = gap.group(0).replace(b"<answertext>5</answertext>", b"<answertext>5:0</answertext>")
    template_files["questions.xml"] = xml.replace(gap.group(0), broken)
    assert rules(template_files) == {"BDG-03", "QB-01", "QB-02"}


def test_template_badge_on_deleted_activity(template_files):
    """Regression EAT course: a badge still required activities that had been deleted."""
    xml = template_files["badges.xml"]
    cmid = re.search(rb"<name>module_(\d+)</name>", xml).group(1)
    template_files["badges.xml"] = xml.replace(b"module_" + cmid, b"module_999999").replace(
        b"<value>" + cmid + b"</value>", b"<value>999999</value>")
    assert rules(template_files) == {"BDG-01", "BDG-03"}


def test_template_ai_feedback_without_prompt(template_files):
    name = next(n for n in template_files if re.fullmatch(r"activities/assign_\d+/assign\.xml", n))
    template_files[name] = re.sub(
        rb"<plugin_config id=\"\d+\">\s*<plugin>aif</plugin>\s*<subtype>assignfeedback</subtype>\s*"
        rb"<name>prompt</name>.*?</plugin_config>", b"", template_files[name], flags=re.S)
    assert rules(template_files) == {"ASG-04", "BDG-03"}
