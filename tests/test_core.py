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
