import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import pytest  # noqa: E402

from builder import NOW, WHITELIST, base_course  # noqa: E402
from mbzcheck.backup import Backup  # noqa: E402
from mbzcheck.validator import validate  # noqa: E402
from mbzcheck.whitelist import Whitelist  # noqa: E402


@pytest.fixture
def whitelist() -> Whitelist:
    return Whitelist.load(WHITELIST)


@pytest.fixture
def course():
    return base_course()


@pytest.fixture
def rules_of(whitelist):
    def run(source) -> set[str]:
        if isinstance(source, Backup):
            backup = source
        elif isinstance(source, dict):
            backup = Backup.from_files(source)
        else:
            backup = Backup.from_files(source.build_files())
        return {f.rule for f in validate(backup, whitelist, now=NOW)}
    return run
