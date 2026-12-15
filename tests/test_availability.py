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
