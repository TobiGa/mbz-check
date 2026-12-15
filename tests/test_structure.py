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


def test_section_sequence_is_ignored(course, rules_of):
    """Restore rebuilds sequence from moodle_backup.xml (restore_module_structure_step), as in the EAT course."""
    course.sequences[100] = "200,300"
    assert rules_of(course) == set()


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
