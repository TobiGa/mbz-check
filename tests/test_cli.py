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
