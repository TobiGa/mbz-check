import tarfile
from pathlib import Path

import pytest

from mbzcheck.backup import Backup
from pack_mbz import pack

ROOT = Path(__file__).resolve().parent.parent


def test_pack_roundtrip(tmp_path):
    folder = tmp_path / "kurs"
    with tarfile.open(ROOT / "template.mbz") as tar:
        tar.extractall(folder, filter="data")
    target = tmp_path / "kurs.mbz"
    pack(folder, target)
    with tarfile.open(target) as tar:
        names = tar.getnames()
    assert "moodle_backup.xml" in names and not any(n.startswith("./") for n in names)
    assert Backup.from_path(target).files == Backup.from_path(ROOT / "template.mbz").files


def test_pack_rejects_folder_without_main_file(tmp_path):
    with pytest.raises(SystemExit, match="moodle_backup.xml"):
        pack(tmp_path, tmp_path / "kurs.mbz")
