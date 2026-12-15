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
