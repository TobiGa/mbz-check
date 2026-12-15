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
