import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import build
from mbzcheck.rules import RULES
from mbzcheck.whitelist import Whitelist

ROOT = Path(__file__).resolve().parent.parent


def test_committed_outputs_are_up_to_date():
    assert (ROOT / "prompt_kurz.md").read_text(encoding="utf-8") == build.render_prompt()
    assert (ROOT / "mbz-check-skill.zip").read_bytes() == build.skill_zip_bytes()


def test_prompt_lists_rules_and_mebis_plugins():
    prompt = build.render_prompt()
    whitelist = Whitelist.load(ROOT / "whitelist.json")
    assert "{{" not in prompt
    assert all(f"**{rule_id}**" in prompt for rule_id in RULES)
    shown = [n for n, p in whitelist.data["plugins"]["mod"].items() if p["enabled"] and n not in build.INTERNAL["mod"]]
    assert all(f"`{name}`" in prompt for name in shown)
    assert "`h5pactivity`" not in prompt and "`qbank`" not in prompt and "`missingtype`" not in prompt
    assert "- `learningmap`: `learningmap(" in prompt


def test_skill_zip_layout():
    with zipfile.ZipFile(io.BytesIO(build.skill_zip_bytes())) as zipped:
        names = zipped.namelist()
        skill = zipped.read("mbz-check/SKILL.md").decode("utf-8")
    assert all(name.startswith("mbz-check/") for name in names)
    assert {"mbz-check/validate_mbz.py", "mbz-check/pack_mbz.py", "mbz-check/whitelist.json",
            "mbz-check/template.mbz", "mbz-check/mbzcheck/checks/questions.py"} <= set(names)
    assert not any("__pycache__" in name for name in names)
    frontmatter = skill.split("---")[1]
    assert [line.split(":")[0] for line in frontmatter.strip().splitlines()] == ["name", "description"]
    assert "name: mbz-check\n" in frontmatter


def test_validator_runs_from_skill_zip(tmp_path):
    with zipfile.ZipFile(io.BytesIO(build.skill_zip_bytes())) as zipped:
        zipped.extractall(tmp_path)
    skill = tmp_path / "mbz-check"
    result = subprocess.run([sys.executable, str(skill / "validate_mbz.py"), str(skill / "template.mbz"), "--json"],
                            capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert [f["rule"] for f in json.loads(result.stdout)["findings"]] == ["BDG-03"]
