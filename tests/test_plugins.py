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
