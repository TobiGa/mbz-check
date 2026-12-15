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
