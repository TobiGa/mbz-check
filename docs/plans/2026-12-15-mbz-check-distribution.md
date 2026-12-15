# mbz-check distribution (part 2 of 2) Implementation Plan

> **For implementers:** Execute this plan task-by-task. Steps use checkbox
> (`- [ ]`) syntax for tracking. Run commands via the operations of skill
> `moodle-dev-scripts`; code checks only in Finalize mode (skill `moodle-finalize`).

**Goal:** Everything a German teacher needs on top of the validator from part 1: a clean `template.mbz` built on Moodle 5.2, a copy-paste prompt (`prompt_kurz.md`), a Claude Skill package (`mbz-check-skill.zip`), a packing helper and a German README.

**Architecture:** Three Moodle CLI scripts in `moodle/` (whitelist export, template build, restore check) run in dev_502 through `moodle/refresh.sh`, which writes `whitelist.json` and `template.mbz` into the repo. `build.py` renders `prompt_kurz.md` and `mbz-check-skill.zip` from two Markdown templates, `mbzcheck/rules.py`, `whitelist.json` and `template.mbz`; both outputs are committed so teachers can download them from GitHub, and a test fails when they are outdated.

**Tech Stack:** Python ≥ 3.11 stdlib (+ pytest for tests), PHP 8.3 Moodle CLI on Moodle 5.2.6 (data generators `\core\test\phpunit\phpunit_util::get_data_generator()` as used by `tool_generator`, `backup_controller`, `restore_controller`), Claude Skills format (folder `mbz-check/` with `SKILL.md`, frontmatter keys `name` = folder name and `description` only).

## Global Constraints

- Target platform: Moodle **5.2.6** (`develop_502` in `~/docker_mbsmoodle_dev_502`), backup `VERSION` = `2026042000`.
- Enabled states from the production admin preset `/var/www/html/mbsconfig/tool_easyconfig/config/config.xml` (`--preset`).
- All teacher-facing text (prompt, SKILL.md, README, script messages) in German; rule IDs stay visible.
- Validator, `pack_mbz.py` and `build.py`: Python standard library only.
- Claude Skill zip: exactly one top folder `mbz-check/` containing `SKILL.md`; frontmatter only `name` and `description`; scripts referenced relative to `SKILL.md`; requires code execution (Pro, Max, Team, Enterprise).
- Original sample MBZ files are never committed.
- Generated files are committed and must be reproducible: `template.mbz`, `whitelist.json` (via `moodle/refresh.sh`), `prompt_kurz.md`, `mbz-check-skill.zip` (via `build.py`).
- Commit messages: English, imperative, no ticket number, subject line only.
- Never start/stop the Docker environment; if `service "webserver" is not running`, ask the user.

## Verified during planning (dev_502, 15.12.)

- All 17 non-standard enabled activity generators work outside PHPUnit (`failed: []`).
- A real backup of the generated course passes the validator with only `BDG-03`.
- Restoring it keeps the AI Feedback config, the Cloze gap grades `5` as correct, the badge criterion is remapped to the restored quiz and the badge is inactive.
- Moodle stores `{1:NUMERICAL:=5:0}` as answer `5` (confirms QB-01/QB-02).
- Question generator overrides merge arrays **by index**: the numerical helper form has 6 answer rows, so overrides must pad to 6 (blank rows with fraction 0 are skipped on save).
- `restore_dbops::create_new_course()` needs an existing category: use `core_course_category::get_default()->id` (category 1 does not exist on dev_502).
- `backup_controller` needs `backup/util/includes/backup_includes.php`; `tgz_extractor` treats `.ARCHIVE_INDEX` as optional.
- CLI output contains redis-lock debug lines in this environment; this is expected noise.
- Implementation note: the hvp generator inserts a fake library `H5P.TestLibrary1` per run; hvp restore maps libraries by name and version, so the template would lose its content type on mebis. `build_template.php` therefore uses the newest installed `H5P.Blanks` (1.7 on dev_502) with a German gap-fill item; the 5 fake library rows from the planning runs were deleted from dev_502.

## File structure

```text
mbz-check/
  moodle/
    export_whitelist.php      moved from repo root (git mv)
    build_template.php        builds the template course and backs it up
    check_restore.php         restores a .mbz and checks the critical points
    refresh.sh                runs all three in a docker_mbsmoodle_dev env
  template.mbz                generated (refresh.sh)
  whitelist.json              generated (refresh.sh)
  pack_mbz.py                 packs a course folder as .mbz
  build.py                    renders prompt_kurz.md and mbz-check-skill.zip
  prompt/prompt_kurz.template.md
  skill/SKILL.template.md
  prompt_kurz.md              generated (build.py)
  mbz-check-skill.zip         generated (build.py)
  README.md                   German, for teachers
  tests/test_template.py  tests/test_pack.py  tests/test_build.py
```

---

### Task 1: Moodle scripts, template course and template tests

**Files:**
- Move: `export_whitelist.php` → `moodle/export_whitelist.php`
- Create: `moodle/build_template.php`, `moodle/check_restore.php`, `moodle/refresh.sh`, `tests/test_template.py`
- Generate: `template.mbz`, `whitelist.json`

**Interfaces:**
- Consumes: `Backup`, `validate`, `Whitelist`, builder `NOW` (part 1).
- Produces: `template.mbz` in the repo root with one activity of each enabled non-standard module type (section 3), assignment „Aufsatz mit KI-Feedback“ (section 1, AI Feedback practice mode), quiz „Test“ with numerical question and Cloze question `{1:NUMERICAL:=5:0#Richtig!}` + `{1:MULTICHOICE:=Berlin#Richtig!~Paris#Falsch}` (section 2), page „Lösungen“ restricted on quiz completion, inactive course badge „Test bestanden“ with activity criterion on the quiz. Command `moodle/refresh.sh <env-dir>`.

- [ ] **Step 1: Write the failing template tests**

`tests/test_template.py`:
```python
import re
from pathlib import Path

import pytest

from builder import NOW
from mbzcheck.backup import Backup
from mbzcheck.validator import validate
from mbzcheck.whitelist import Whitelist

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def template_files() -> dict[str, bytes]:
    return dict(Backup.from_path(ROOT / "template.mbz").files)


def rules(files: dict[str, bytes]) -> set[str]:
    whitelist = Whitelist.load(ROOT / "whitelist.json")
    return {f.rule for f in validate(Backup.from_files(files), whitelist, now=NOW)}


def test_template_passes(template_files):
    assert rules(template_files) == {"BDG-03"}


def test_template_cloze_answer_with_tolerance_syntax(template_files):
    """Regression Mathe_7_Kurs_V5.mbz: the AI stored the gap {1:NUMERICAL:=5:0} as answer "5:0"."""
    xml = template_files["questions.xml"]
    gap = re.search(rb"\{1:NUMERICAL:=5:0#Richtig!\}</questiontext>.*?<answertext>5</answertext>", xml, re.S)
    broken = gap.group(0).replace(b"<answertext>5</answertext>", b"<answertext>5:0</answertext>")
    template_files["questions.xml"] = xml.replace(gap.group(0), broken)
    assert rules(template_files) == {"BDG-03", "QB-01", "QB-02"}


def test_template_badge_on_deleted_activity(template_files):
    """Regression EAT course: a badge still required activities that had been deleted."""
    xml = template_files["badges.xml"]
    cmid = re.search(rb"<name>module_(\d+)</name>", xml).group(1)
    template_files["badges.xml"] = xml.replace(b"module_" + cmid, b"module_999999").replace(
        b"<value>" + cmid + b"</value>", b"<value>999999</value>")
    assert rules(template_files) == {"BDG-01", "BDG-03"}


def test_template_ai_feedback_without_prompt(template_files):
    name = next(n for n in template_files if re.fullmatch(r"activities/assign_\d+/assign\.xml", n))
    template_files[name] = re.sub(
        rb"<plugin_config id=\"\d+\">\s*<plugin>aif</plugin>\s*<subtype>assignfeedback</subtype>\s*"
        rb"<name>prompt</name>.*?</plugin_config>", b"", template_files[name], flags=re.S)
    assert rules(template_files) == {"ASG-04", "BDG-03"}
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_template.py`
Expected: 4 errors with `FileNotFoundError: … template.mbz`.

- [ ] **Step 3: Move the whitelist export**

Run: `git mv export_whitelist.php moodle/export_whitelist.php`
In `moodle/export_whitelist.php` replace the usage lines in the docblock with:
```php
 * Usage: see moodle/refresh.sh, or inside the webserver container:
 *   php export_whitelist.php --output=/tmp/whitelist.json [--preset=/var/www/html/mbsconfig/tool_easyconfig/config/config.xml]
```

- [ ] **Step 4: Write the template build script**

`moodle/build_template.php`:
```php
<?php
// This file is part of Moodle - http://moodle.org/
//
// Moodle is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// Moodle is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with Moodle.  If not, see <http://www.gnu.org/licenses/>.

/**
 * Builds the mbz-check template course with the data generators, backs it up without user data and deletes it again.
 *
 * Usage (inside the webserver container): php build_template.php --output=/tmp/template.mbz [--keep]
 *
 * @copyright  2026 ISB Bayern
 * @author     Tobias Garske
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

define('CLI_SCRIPT', true);

require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/badgeslib.php');
require_once($CFG->dirroot . '/backup/util/includes/backup_includes.php');
require_once($CFG->dirroot . '/mod/quiz/locallib.php');

[$options] = cli_get_params(['output' => '', 'keep' => false, 'help' => false], ['h' => 'help']);
if ($options['help'] || $options['output'] === '') {
    cli_writeln('Usage: php build_template.php --output=/path/to/template.mbz [--keep]');
    exit($options['help'] ? 0 : 1);
}

\core\session\manager::set_user(get_admin());
$generator = \core\test\phpunit\phpunit_util::get_data_generator();
$now = \core\di::get(\core\clock::class)->time();

$course = $generator->create_course([
    'fullname' => 'mbz-check Vorlage',
    'shortname' => 'mbzcheck-vorlage-' . $now,
    'format' => 'topics',
    'numsections' => 3,
    'enablecompletion' => 1,
]);

// Assignment in practice mode: AI feedback is shown to students immediately (ASG-* rules).
$generator->create_module('assign', [
    'course' => $course->id,
    'section' => 1,
    'name' => 'Aufsatz mit KI-Feedback',
    'intro' => '<p>Schreibe einen kurzen Aufsatz. Du bekommst sofort ein KI-Feedback.</p>',
    'grade' => 100,
    'markingworkflow' => 0,
    'submissiondrafts' => 0,
    'assignsubmission_onlinetext_enabled' => 1,
    'assignsubmission_file_enabled' => 0,
    'assignfeedback_comments_enabled' => 1,
    'assignfeedback_aif_enabled' => 1,
    'assignfeedback_aif_prompt' => 'Gib freundliches, konkretes Feedback zu Inhalt, Aufbau und Sprache.',
    'assignfeedback_aif_autogenerate' => 1,
]);

$quiz = $generator->create_module('quiz', [
    'course' => $course->id,
    'section' => 2,
    'name' => 'Test',
    'intro' => '<p>Kurzer Test.</p>',
    'grade' => 10,
    'sumgrades' => 2,
    'gradepass' => 5,
    'completion' => COMPLETION_TRACKING_AUTOMATIC,
    'completionusegrade' => 1,
    'completionpassgrade' => 1,
]);
$questiongenerator = $generator->get_plugin_generator('core_question');
$category = $questiongenerator->create_question_category(['contextid' => context_module::instance($quiz->cmid)->id]);
$numerical = $questiongenerator->create_question('numerical', null, [
    'category' => $category->id,
    'name' => 'Zahlenantwort',
    'questiontext' => ['text' => '<p>Wie viel ist 2 + 3?</p>', 'format' => FORMAT_HTML],
    'generalfeedback' => ['text' => '<p>2 + 3 = 5</p>', 'format' => FORMAT_HTML],
    // The helper form has 6 answer rows and overrides merge by index: blank rows with fraction 0 are skipped on save.
    'answer' => ['5', '*', '', '', '', ''],
    'fraction' => ['1.0', '0.0', '0.0', '0.0', '0.0', '0.0'],
    'tolerance' => [0, 0, 0, 0, 0, 0],
    'feedback' => array_merge(
        [['text' => 'Richtig!', 'format' => FORMAT_HTML], ['text' => 'Leider falsch.', 'format' => FORMAT_HTML]],
        array_fill(0, 4, ['text' => '', 'format' => FORMAT_HTML])
    ),
]);
$cloze = $questiongenerator->create_question('multianswer', 'twosubq', [
    'category' => $category->id,
    'name' => 'Lückentext',
    'hint' => [],
    'generalfeedback' => ['text' => '', 'format' => FORMAT_HTML],
    'questiontext' => [
        'text' => '<p>2 + 3 = {1:NUMERICAL:=5:0#Richtig!} Hauptstadt: {1:MULTICHOICE:=Berlin#Richtig!~Paris#Falsch}</p>',
        'format' => FORMAT_HTML,
    ],
]);
quiz_add_quiz_question($numerical->id, $quiz);
quiz_add_quiz_question($cloze->id, $quiz);

$generator->create_module('page', [
    'course' => $course->id,
    'section' => 2,
    'name' => 'Lösungen',
    'intro' => '',
    'content' => '<p>Die Lösungen erscheinen, sobald der Test bestanden ist.</p>',
    'completion' => COMPLETION_TRACKING_AUTOMATIC,
    'completionview' => 1,
    'availability' => json_encode([
        'op' => '&',
        'showc' => [true],
        'c' => [['type' => 'completion', 'cm' => (int) $quiz->cmid, 'e' => COMPLETION_COMPLETE]],
    ]),
]);

$failed = [];
foreach (core_plugin_manager::instance()->get_plugins_of_type('mod') as $name => $info) {
    if ($info->is_standard() || !$info->is_enabled()) {
        continue;
    }
    try {
        $generator->create_module($name, ['course' => $course->id, 'section' => 3, 'name' => "Beispiel {$name}"]);
    } catch (\Throwable $e) {
        $failed[$name] = get_class($e) . ': ' . $e->getMessage();
    }
}

$badge = $generator->get_plugin_generator('core_badges')->create_badge([
    'name' => 'Test bestanden',
    'description' => 'Für das Bestehen des Tests.',
    'type' => BADGE_TYPE_COURSE,
    'courseid' => $course->id,
    'status' => BADGE_STATUS_INACTIVE,
    'language' => 'de',
]);
award_criteria::build(['criteriatype' => BADGE_CRITERIA_TYPE_OVERALL, 'badgeid' => $badge->id])
    ->save(['agg' => BADGE_CRITERIA_AGGREGATION_ALL]);
award_criteria::build(['criteriatype' => BADGE_CRITERIA_TYPE_ACTIVITY, 'badgeid' => $badge->id])
    ->save(['module_' . $quiz->cmid => $quiz->cmid, 'agg' => BADGE_CRITERIA_AGGREGATION_ALL]);

$controller = new backup_controller(backup::TYPE_1COURSE, $course->id, backup::FORMAT_MOODLE, backup::INTERACTIVE_NO,
    backup::MODE_GENERAL, get_admin()->id);
$settings = [
    'users' => 0, 'anonymize' => 0, 'role_assignments' => 0, 'comments' => 0, 'userscompletion' => 0, 'logs' => 0,
    'grade_histories' => 0, 'badges' => 1, 'activities' => 1, 'blocks' => 1, 'questionbank' => 1,
];
foreach ($settings as $name => $value) {
    if ($controller->get_plan()->setting_exists($name)) {
        $controller->get_plan()->get_setting($name)->set_value($value);
    }
}
$controller->execute_plan();
$file = $controller->get_results()['backup_destination'];
$file->copy_content_to($options['output']);
$file->delete();
$controller->destroy();

if (!$options['keep']) {
    delete_course($course, false);
}
if ($failed) {
    cli_error('Generators failed: ' . json_encode($failed, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
}
cli_writeln("Wrote {$options['output']}.");
```

- [ ] **Step 5: Write the restore check script**

`moodle/check_restore.php`:
```php
<?php
// This file is part of Moodle - http://moodle.org/
//
// Moodle is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// Moodle is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with Moodle.  If not, see <http://www.gnu.org/licenses/>.

/**
 * Restores the mbz-check template into a new course, checks the critical points and deletes the course again.
 *
 * Usage (inside the webserver container): php check_restore.php --file=/tmp/template.mbz [--keep]
 *
 * @copyright  2026 ISB Bayern
 * @author     Tobias Garske
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

define('CLI_SCRIPT', true);

require('/var/www/html/config.php');
require_once($CFG->libdir . '/clilib.php');
require_once($CFG->libdir . '/badgeslib.php');
require_once($CFG->dirroot . '/backup/util/includes/restore_includes.php');

[$options] = cli_get_params(['file' => '', 'keep' => false, 'help' => false], ['h' => 'help']);
if ($options['help'] || $options['file'] === '') {
    cli_writeln('Usage: php check_restore.php --file=/path/to/template.mbz [--keep]');
    exit($options['help'] ? 0 : 1);
}

\core\session\manager::set_user(get_admin());
$now = \core\di::get(\core\clock::class)->time();

$tempdir = restore_controller::get_tempdir_name(SITEID, get_admin()->id);
$temppath = make_backup_temp_directory($tempdir);
get_file_packer('application/vnd.moodle.backup')->extract_to_pathname($options['file'], $temppath);
$expectedactivities = count(glob("{$temppath}/activities/*", GLOB_ONLYDIR));
$courseid = restore_dbops::create_new_course('mbz-check Restore-Test', 'mbzcheck-restore-' . $now,
    core_course_category::get_default()->id);
$controller = new restore_controller($tempdir, $courseid, backup::INTERACTIVE_NO, backup::MODE_GENERAL, get_admin()->id,
    backup::TARGET_NEW_COURSE);
$controller->execute_precheck();
$controller->execute_plan();
$controller->destroy();

$failures = [];
$check = function (string $label, bool $ok) use (&$failures): void {
    cli_writeln(($ok ? 'OK   ' : 'FAIL ') . $label);
    if (!$ok) {
        $failures[] = $label;
    }
};

$modinfo = get_fast_modinfo($courseid);
$check("All {$expectedactivities} activities restored", count($modinfo->get_cms()) === $expectedactivities);

$assign = current($modinfo->get_instances_of('assign'));
$aif = $DB->get_records_menu('assign_plugin_config',
    ['assignment' => $assign->instance, 'subtype' => 'assignfeedback', 'plugin' => 'aif'], '', 'name, value');
$check('AI Feedback enabled, prompt and autogenerate restored',
    ($aif['enabled'] ?? '') === '1' && trim($aif['prompt'] ?? '') !== '' && ($aif['autogenerate'] ?? '') === '1');

$quiz = current($modinfo->get_instances_of('quiz'));
$sql = "SELECT q.id
          FROM {question} q
          JOIN {question_versions} qv ON qv.questionid = q.id
          JOIN {question_references} qr ON qr.questionbankentryid = qv.questionbankentryid
         WHERE qr.usingcontextid = :contextid AND q.qtype = :qtype";
$clozeid = $DB->get_field_sql($sql, ['contextid' => context_module::instance($quiz->id)->id, 'qtype' => 'multianswer']);
$cloze = question_bank::load_question($clozeid);
$gap = current(array_filter($cloze->subquestions, fn($sub) => $sub->get_type_name() === 'numerical'));
$check('Cloze numerical gap grades the answer 5 as correct', $gap->get_matching_answer(5, null)->fraction == 1);

$badge = $DB->get_record('badge', ['courseid' => $courseid], '*', MUST_EXIST);
$sql = "SELECT p.value
          FROM {badge_criteria_param} p
          JOIN {badge_criteria} c ON c.id = p.critid
         WHERE c.badgeid = :badgeid AND c.criteriatype = :criteriatype";
$target = $DB->get_field_sql($sql, ['badgeid' => $badge->id, 'criteriatype' => BADGE_CRITERIA_TYPE_ACTIVITY]);
$check('Badge criterion points to the restored quiz', (int) $target === (int) $quiz->id);
$check('Badge is inactive after restore', (int) $badge->status === BADGE_STATUS_INACTIVE);

if (!$options['keep']) {
    delete_course($courseid, false);
}
if ($failures) {
    cli_error('Restore checks failed: ' . count($failures));
}
cli_writeln('All restore checks passed.');
```

- [ ] **Step 6: Write the refresh script**

`moodle/refresh.sh`:
```bash
#!/usr/bin/env bash
# Regenerates whitelist.json and template.mbz from a docker_mbsmoodle_dev environment with Moodle 5.2.
# Usage: moodle/refresh.sh ~/docker_mbsmoodle_dev_502
set -euo pipefail

ENV_DIR=${1:?"Pfad zur docker_mbsmoodle_dev-Umgebung (Moodle 5.2) angeben"}
REPO=$(cd "$(dirname "$0")/.." && pwd)
PRESET=/var/www/html/mbsconfig/tool_easyconfig/config/config.xml
SCRIPTS=(export_whitelist.php build_template.php check_restore.php)

cd "$ENV_DIR"
dc() { bin/moodle-docker-compose "$@"; }
cleanup() { dc exec -T webserver rm -f "${SCRIPTS[@]/#//tmp/}" /tmp/whitelist.json /tmp/template.mbz; }
trap cleanup EXIT

for script in "${SCRIPTS[@]}"; do
    dc cp "$REPO/moodle/$script" "webserver:/tmp/$script"
done
dc exec -T webserver php /tmp/export_whitelist.php --output=/tmp/whitelist.json --preset="$PRESET"
dc exec -T webserver php /tmp/build_template.php --output=/tmp/template.mbz
dc exec -T webserver php /tmp/check_restore.php --file=/tmp/template.mbz
dc cp webserver:/tmp/whitelist.json "$REPO/whitelist.json"
dc cp webserver:/tmp/template.mbz "$REPO/template.mbz"
echo "whitelist.json und template.mbz aktualisiert. Danach: python3 build.py"
```

Run: `chmod +x moodle/refresh.sh`

- [ ] **Step 7: Generate whitelist and template**

Prerequisite: dev_502 is running (`bin/moodle-docker-compose ps --services --filter status=running` in `~/docker_mbsmoodle_dev_502` lists `webserver`); otherwise ask the user.

Run: `moodle/refresh.sh ~/docker_mbsmoodle_dev_502`
Expected (between redis-lock and backup-controller debug lines): `Wrote /tmp/whitelist.json: Moodle 5.2.6 …`, `Wrote /tmp/template.mbz.`, five `OK` lines from the restore check, `All restore checks passed.`, final German line. Exit code 0.

Then check no test course is left over:
Run (in `~/docker_mbsmoodle_dev_502`): `bin/moodle-docker-compose exec -T webserver php -r 'define("CLI_SCRIPT",1); require "/var/www/html/config.php"; echo json_encode($DB->get_records_select_menu("course", $DB->sql_like("shortname", ":s"), ["s" => "mbzcheck-%"], "", "id, shortname")), "\n";'`
Expected: last line `[]`.

- [ ] **Step 8: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `71 passed`. `git diff --stat whitelist.json` shows only the `generated` timestamp line (or real plugin changes since part 1 – check them).

- [ ] **Step 9: Commit**

```bash
git add moodle tests/test_template.py template.mbz whitelist.json
git commit -m "Add template course built on Moodle 5.2 with restore check"
```

---

### Task 2: Packing helper `pack_mbz.py`

**Files:**
- Create: `pack_mbz.py`, `tests/test_pack.py`

**Interfaces:**
- Consumes: `template.mbz` (Task 1), `Backup`.
- Produces: `pack_mbz.pack(folder: Path, target: Path) -> None` (raises `SystemExit` with a German message if `moodle_backup.xml` is missing); command `python3 pack_mbz.py <ordner> <datei.mbz>`. Archive members are relative paths without `./`, in sorted order, including hidden files such as `.ARCHIVE_INDEX`.

- [ ] **Step 1: Write the failing tests**

`tests/test_pack.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_pack.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pack_mbz'`.

- [ ] **Step 3: Implement**

`pack_mbz.py`:
```python
#!/usr/bin/env python3
"""Packt einen entpackten Kursordner als .mbz. Aufruf: python3 pack_mbz.py <ordner> <datei.mbz>"""

from __future__ import annotations

import sys
import tarfile
from pathlib import Path


def pack(folder: Path, target: Path) -> None:
    if not (folder / "moodle_backup.xml").is_file():
        raise SystemExit(f"Im Ordner {folder} fehlt moodle_backup.xml auf oberster Ebene.")
    with tarfile.open(target, "w:gz") as tar:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            tar.add(path, arcname=path.relative_to(folder).as_posix())


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Aufruf: python3 pack_mbz.py <ordner> <datei.mbz>")
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
    print(f"{sys.argv[2]} geschrieben.")
```

`tests/conftest.py` already puts the repo root on `sys.path`, so `from pack_mbz import pack` works.

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `73 passed`

- [ ] **Step 5: Commit**

```bash
chmod +x pack_mbz.py
git add pack_mbz.py tests/test_pack.py
git commit -m "Add helper to pack a course folder as .mbz"
```

---

### Task 3: `build.py`, short prompt and Claude Skill

**Files:**
- Create: `build.py`, `prompt/prompt_kurz.template.md`, `skill/SKILL.template.md`, `tests/test_build.py`
- Generate: `prompt_kurz.md`, `mbz-check-skill.zip`
- Modify: `.gitignore` (remove `dist/`, no longer used)

**Interfaces:**
- Consumes: `RULES`, `RULES_VERSION`, `Whitelist`, `Backup.activities/instance` (part 1), `template.mbz`, `whitelist.json` (Task 1), `pack_mbz.py` (Task 2).
- Produces: `build.render_prompt() -> str`, `build.render_skill() -> str`, `build.skill_zip_bytes() -> bytes` (deterministic: sorted entries, fixed timestamp), `build.main(argv) -> int` with `--check` (exit 1 if a committed output is outdated). Placeholders in both templates: `{{PLATFORM}}`, `{{RULES_VERSION}}`, `{{GENERATED}}`, `{{MODULES}}`, `{{FORMATS}}`, `{{QTYPES}}`, `{{RULES}}`, `{{SKELETONS}}`.

- [ ] **Step 1: Write the failing tests**

`tests/test_build.py`:
```python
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
    assert all(f"`{name}`" in prompt for name, p in whitelist.data["plugins"]["mod"].items() if p["enabled"])
    assert "`h5pactivity`" not in prompt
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/bin/pytest -q tests/test_build.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'build'`.

- [ ] **Step 3: Write the prompt template**

`prompt/prompt_kurz.template.md`:
```markdown
# Prompt: mebis-Kurse mit KI erstellen und prüfen

Diesen Text vollständig in den KI-Chat kopieren (z. B. Claude oder ChatGPT) und darunter die eigene Aufgabe schreiben.
Wenn möglich zusätzlich die Vorlage [template.mbz](https://github.com/TobiGa/mbz-check/raw/main/template.mbz)
oder eine eigene mebis-Kurssicherung hochladen.

---

Du hilfst einer Lehrkraft, eine Moodle-Kurssicherung (.mbz) für **mebis** (ByCS-Lernplattform, {{PLATFORM}})
zu erstellen, zu ändern oder zu prüfen. Antworte auf Deutsch und ohne Fachjargon.

## Grundregeln

1. Schreibe eine .mbz nie von Grund auf neu. Gehe immer von einer hochgeladenen Kurssicherung oder der Vorlage
   template.mbz aus und ändere nur das Nötige. Kopiere für neue Aktivitäten einen passenden Aktivitätsordner.
2. Eine .mbz ist ein tar.gz-Archiv. moodle_backup.xml liegt auf oberster Ebene, nicht in einem Unterordner.
3. Jede Aktivität braucht eine eigene, eindeutige ID, überall gleich verwendet: Ordner `activities/<typ>_<id>/` mit
   module.xml, `<typ>.xml`, grades.xml, inforef.xml und roles.xml sowie in moodle_backup.xml einen Eintrag unter
   contents/activities und die Einstellungen `<typ>_<id>_included` und `<typ>_<id>_userinfo`.
4. Verwende nur, was es in mebis gibt:
   - Aktivitäten: {{MODULES}}
   - Kursformate: {{FORMATS}}
   - Fragetypen: {{QTYPES}}
5. Keine Nutzerdaten (Teilnehmende, Abgaben, Bewertungen) in die Sicherung aufnehmen.

## Regeln mit Lösung

{{RULES}}

## Aufbau der mebis-eigenen Aktivitäten

Diese Aktivitätstypen gibt es im Standard-Moodle nicht. So ist `activities/<typ>_<id>/<typ>.xml` aufgebaut
(Elementnamen, in Klammern die Unterelemente). Vollständige Beispiele enthält template.mbz.

{{SKELETONS}}

## Prüfen

Soll eine .mbz geprüft werden: entpacke sie, prüfe jede Regel oben und antworte mit einer Tabelle
„Regel | OK/Problem | Was tun“. Nenne bei Problemen die betroffene Aktivität, Frage oder den Badge.

Diese Prüfung durch die KI ist nur eine Checkliste. Zuverlässig prüft das Skript validate_mbz.py aus dem Projekt
mbz-check oder der Claude-Skill „mbz-check“.

---

Stand: Regeln v{{RULES_VERSION}}, Plugin-Liste vom {{GENERATED}}.
```

- [ ] **Step 4: Write the Skill template**

`skill/SKILL.template.md`:
```markdown
---
name: mbz-check
description: Erstellt, ändert, repariert und prüft Moodle-Kurssicherungen (.mbz) für mebis, die ByCS-Lernplattform ({{PLATFORM}}). Verwenden, sobald eine .mbz-Datei hochgeladen wird oder jemand einen Moodle- bzw. mebis-Kurs als Kurssicherung erstellen, reparieren oder prüfen möchte.
---

# mbz-check

Du unterstützt Lehrkräfte in Bayern, die Kurse für mebis mit KI-Hilfe als Moodle-Kurssicherung (.mbz) bauen.
Antworte immer auf Deutsch, freundlich und ohne Fachjargon. Nenne trotzdem die Regel-IDs (z. B. ASG-02), damit der
mebis-Support sie zuordnen kann.

## Dateien dieses Skills

Pfade relativ zu dieser SKILL.md; rufe die Skripte mit vollem Pfad auf.

- `validate_mbz.py` (mit Ordner `mbzcheck/`): prüft eine .mbz.
  `python3 validate_mbz.py <datei.mbz> --json` – Exit-Code 0 = keine Fehler, 1 = Fehler, 2 = Datei nicht lesbar.
- `pack_mbz.py`: packt einen entpackten Kursordner korrekt als .mbz: `python3 pack_mbz.py <ordner> <datei.mbz>`.
- `template.mbz`: saubere mebis-Kurssicherung mit je einer Beispielaktivität jedes mebis-eigenen Typs, einer Aufgabe
  mit KI-Feedback (Übungsmodus), einem Test mit Zahlen- und Lückentextfrage, einer Seite mit Voraussetzung und einem
  Badge.
- `whitelist.json`: alle in mebis verfügbaren Plugins.

## Eine hochgeladene .mbz prüfen

1. `python3 validate_mbz.py <datei> --json` ausführen.
2. Ergebnis erklären, zuerst Fehler, dann Warnungen. Je Befund: was betroffen ist (Aktivität, Frage, Badge), warum es
   für Schülerinnen und Schüler ein Problem ist und wie es behoben wird – in der Datei oder nach dem Wiederherstellen
   in mebis.
3. Anbieten, die Datei zu reparieren. Ohne Rückfrage nur eindeutige Fälle:
   - QB-01/QB-02: Antwort und Toleranz trennen (`5:0` → Antwort `5`, Toleranz `0` in `numerical_record`),
     Teilfragen an den Lückentext angleichen.
   - ASG-01, ASG-04: fehlende `plugin_config`-Einträge ergänzen (einen fehlenden Prompt bei der Lehrkraft erfragen).
   - STR-01: mit `pack_mbz.py` neu packen.
   Alles andere zuerst mit der Lehrkraft klären, z. B. bei BDG-01, welche Aktivität der Badge verlangen soll.
4. Nach jeder Reparatur erneut prüfen und die Datei als `<name>_korrigiert.mbz` ausgeben.

## Einen neuen Kurs erstellen

1. Kurz klären: Fach, Jahrgangsstufe, Themen bzw. Abschnitte, gewünschte Aktivitäten. Bei Aufgaben mit KI-Feedback:
   Sollen Schülerinnen und Schüler das Feedback sofort sehen (Übungsmodus, `markingworkflow=0`) oder erst nach
   Freigabe durch die Lehrkraft (`markingworkflow=1`)?
2. `template.mbz` (oder eine hochgeladene Kurssicherung) entpacken und als Grundlage verwenden. Nie XML von Grund auf
   schreiben: für jede neue Aktivität den passenden Ordner der Vorlage kopieren.
3. Jeder Aktivität eine neue, eindeutige ID geben und überall gleich verwenden: Ordner `activities/<typ>_<id>`,
   `module.xml` (`<module id>`, `sectionid`), `<typ>.xml` (`moduleid`), `moodle_backup.xml` (contents/activities und
   die Einstellungen `<typ>_<id>_included`, `<typ>_<id>_userinfo`). Die Reihenfolge im Kurs ergibt sich aus der
   Reihenfolge in `moodle_backup.xml`.
4. Nicht benötigte Beispielaktivitäten der Vorlage vollständig entfernen: Ordner, Einträge und Einstellungen in
   `moodle_backup.xml` sowie Verweise in Badges und Voraussetzungen.
5. Mit `pack_mbz.py` packen, mit `validate_mbz.py` prüfen und Fehler beheben – höchstens 3 Durchgänge, danach die
   verbleibenden Probleme erklären.
6. Die .mbz ausgeben, mit einer kurzen Liste: was enthalten ist, welche Warnungen bleiben und was die Lehrkraft nach
   dem Wiederherstellen in mebis tun muss (z. B. Badges aktivieren, BDG-03).

## In mebis verfügbar ({{PLATFORM}})

- Aktivitäten: {{MODULES}}
- Kursformate: {{FORMATS}}
- Fragetypen: {{QTYPES}}

## Regeln (v{{RULES_VERSION}})

{{RULES}}

## Aufbau der mebis-eigenen Aktivitäten

Kurzform (Elementnamen, in Klammern die Unterelemente); vollständige Beispiele in `template.mbz`:

{{SKELETONS}}
```

- [ ] **Step 5: Implement `build.py`**

`build.py`:
```python
#!/usr/bin/env python3
"""Erzeugt prompt_kurz.md und mbz-check-skill.zip. Aufruf: python3 build.py [--check]"""

from __future__ import annotations

import argparse
import io
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from mbzcheck.backup import Backup
from mbzcheck.rules import RULES, RULES_VERSION
from mbzcheck.whitelist import Whitelist

ROOT = Path(__file__).resolve().parent
SKILL_NAME = "mbz-check"
SKILL_FILES = ("validate_mbz.py", "pack_mbz.py", "whitelist.json", "template.mbz")
SEVERITY = {"error": "Fehler", "warning": "Warnung"}
# A fixed timestamp keeps the zip byte-identical between builds, so the test can detect outdated files.
ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def plugin_list(whitelist: Whitelist, ptype: str) -> str:
    names = sorted(n for n, p in whitelist.data["plugins"][ptype].items() if p["enabled"])
    return ", ".join(f"`{name}`" for name in names)


def rules_markdown() -> str:
    lines: list[str] = []
    group = None
    for rule in RULES.values():
        if rule.group != group:
            group = rule.group
            lines += ["", f"### {group}", ""]
        lines.append(f"- **{rule.id}** ({SEVERITY[rule.severity]}): {rule.title} → {rule.fix}")
    return "\n".join(lines).strip()


def shape(element: ET.Element) -> str:
    """Element name with the distinct shapes of its children, e.g. board(name, columns(column(name)))."""
    children: list[str] = []
    for child in element:
        child_shape = shape(child)
        if child_shape not in children:
            children.append(child_shape)
    return f"{element.tag}({', '.join(children)})" if children else element.tag


def skeletons(whitelist: Whitelist, backup: Backup) -> str:
    lines = []
    for act in sorted(backup.activities(), key=lambda a: a.modulename):
        plugin = whitelist.data["plugins"]["mod"].get(act.modulename)
        instance = backup.instance(act)
        if plugin and not plugin["standard"] and instance is not None:
            lines.append(f"- `{act.modulename}`: `{shape(instance)}`")
    return "\n".join(lines)


def values() -> dict[str, str]:
    whitelist = Whitelist.load(ROOT / "whitelist.json")
    backup = Backup.from_path(ROOT / "template.mbz")
    return {
        "PLATFORM": "Moodle " + ".".join(whitelist.release.split(".")[:2]),
        "RULES_VERSION": RULES_VERSION,
        "GENERATED": whitelist.generated[:10],
        "MODULES": plugin_list(whitelist, "mod"),
        "FORMATS": plugin_list(whitelist, "format"),
        "QTYPES": plugin_list(whitelist, "qtype"),
        "RULES": rules_markdown(),
        "SKELETONS": skeletons(whitelist, backup),
    }


def render(template: Path) -> str:
    text = template.read_text(encoding="utf-8")
    for key, value in values().items():
        text = text.replace("{{" + key + "}}", value)
    if "{{" in text:
        raise ValueError(f"Unbekannter Platzhalter in {template.name}.")
    return text


def render_prompt() -> str:
    return render(ROOT / "prompt" / "prompt_kurz.template.md")


def render_skill() -> str:
    return render(ROOT / "skill" / "SKILL.template.md")


def skill_files() -> dict[str, bytes]:
    files = {"SKILL.md": render_skill().encode("utf-8")}
    for name in SKILL_FILES:
        files[name] = (ROOT / name).read_bytes()
    for path in sorted((ROOT / "mbzcheck").rglob("*.py")):
        files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    return files


def skill_zip_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        for name, content in sorted(skill_files().items()):
            info = zipfile.ZipInfo(f"{SKILL_NAME}/{name}", date_time=ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zipped.writestr(info, content)
    return buffer.getvalue()


OUTPUTS = {
    "prompt_kurz.md": lambda: render_prompt().encode("utf-8"),
    "mbz-check-skill.zip": skill_zip_bytes,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Erzeugt prompt_kurz.md und mbz-check-skill.zip.")
    parser.add_argument("--check", action="store_true", help="Nur prüfen, ob die Dateien aktuell sind.")
    args = parser.parse_args(argv)
    outdated = []
    for name, output in OUTPUTS.items():
        content = output()
        path = ROOT / name
        if path.exists() and path.read_bytes() == content:
            continue
        if args.check:
            outdated.append(name)
        else:
            path.write_bytes(content)
            print(f"{name} geschrieben.")
    if outdated:
        print("Veraltet: " + ", ".join(outdated) + " – bitte python3 build.py ausführen.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

In `.gitignore` remove the line `dist/`.

- [ ] **Step 6: Generate the outputs and review them**

Run: `chmod +x build.py && python3 build.py && python3 build.py --check; echo "exit=$?"`
Expected: `prompt_kurz.md geschrieben.`, `mbz-check-skill.zip geschrieben.`, then `exit=0`.

Review `prompt_kurz.md` by reading it completely: German throughout, every rule with its fix, `h5pactivity` and `bigbluebuttonbn` absent from the activity list, 17 skeleton lines, length roughly 15–20 KB. Fix wording in the templates or in `mbzcheck/rules.py` (then rerun `python3 build.py`) – never edit the generated file.

> Implementation note: the review found the internal plugins `qbank` (question bank storage module) and `missingtype` (placeholder for broken questions) in the lists. `build.py` hides them via `INTERNAL`; the test checks this.

- [ ] **Step 7: Run tests to verify they pass**

Run: `.venv/bin/pytest -q`
Expected: `77 passed`

- [ ] **Step 8: Commit**

```bash
git add build.py prompt skill tests/test_build.py prompt_kurz.md mbz-check-skill.zip .gitignore
git commit -m "Add build of the short prompt and the Claude Skill package"
```

---

### Task 4: German README, spec update and hand-over

**Files:**
- Create: `README.md`
- Modify: `docs/specs/2026-12-14-mbz-check-design.md`

**Interfaces:**
- Consumes: everything above.
- Produces: the public entry page of https://github.com/TobiGa/mbz-check.

- [ ] **Step 1: Write the README**

`README.md`:
````markdown
# mbz-check – mebis-Kurse mit KI sicher erstellen

Viele Lehrkräfte lassen sich von einer KI (z. B. Claude oder ChatGPT) Moodle-Kurse als Kurssicherung (.mbz)
erstellen und stellen sie in mebis wieder her. Solche Dateien lassen sich oft ohne Fehlermeldung wiederherstellen
und sind trotzdem fehlerhaft: KI-Feedback kommt nie bei den Schülerinnen und Schülern an, Lückentextfragen lassen
sich nicht bewerten oder Badges können nie verliehen werden.

mbz-check hilft auf drei Wegen:

| Weg | Für wen | Was er leistet |
|---|---|---|
| 1. Prompt kopieren | alle | Die KI kennt mebis und die wichtigsten Regeln. Die Prüfung ist nur eine Checkliste. |
| 2. Claude-Skill | Claude Pro, Max, Team oder Enterprise | Claude prüft jede .mbz mit einem Prüfskript, repariert eindeutige Fehler und baut neue Kurse aus einer geprüften Vorlage. |
| 3. Selbst prüfen | wer Python installiert hat | `python3 validate_mbz.py kurs.mbz` |

## 1. Prompt kopieren

1. [prompt_kurz.md](prompt_kurz.md) öffnen und den Text zwischen den beiden Linien kopieren.
2. In den KI-Chat einfügen und darunter die eigene Aufgabe schreiben, z. B. „Erstelle einen Kurs zum Thema …“
   oder „Prüfe die angehängte .mbz“.
3. Wenn möglich zusätzlich [template.mbz](template.mbz) (Download-Knopf) oder eine eigene mebis-Kurssicherung
   hochladen.

## 2. Claude-Skill installieren

Voraussetzung: Claude Pro, Max, Team oder Enterprise mit eingeschalteter Code-Ausführung.

1. [mbz-check-skill.zip](mbz-check-skill.zip) herunterladen (nicht entpacken).
2. In Claude in den Einstellungen den Bereich für Skills öffnen, „Skill hochladen“ wählen, die Zip-Datei auswählen
   und den Skill einschalten.
3. Im Chat eine .mbz hochladen und „Bitte prüfen“ schreiben – oder den gewünschten Kurs beschreiben.

## 3. Selbst prüfen

Python 3.11 oder neuer genügt, weitere Pakete sind nicht nötig. Projekt herunterladen (Code → Download ZIP),
entpacken und im Ordner ausführen:

```
python3 validate_mbz.py meinkurs.mbz
```

Fehler müssen vor dem Wiederherstellen behoben werden, Warnungen bitte prüfen.
Exit-Code: 0 = keine Fehler, 1 = Fehler gefunden, 2 = Datei nicht lesbar.

## Was geprüft wird

| Bereich | Beispiele |
|---|---|
| Struktur (STR) | Archiv richtig gepackt, XML gültig, IDs und Dateien vollständig, keine Nutzerdaten |
| Plugins (WL) | nur Aktivitäten, Blöcke, Kursformate, Fragetypen und Voraussetzungen, die es in mebis gibt |
| Aufgabe (ASG) | KI-Feedback richtig eingerichtet und für Schülerinnen und Schüler sichtbar |
| Fragen (QB) | Zahlenantworten und Lückentexte bewertbar, Bestehensgrenze gesetzt |
| Voraussetzungen (AVL) | Bedingungen gültig und erfüllbar, Aktivitätsabschluss eingerichtet |
| Badges (BDG) | Badges verweisen auf vorhandene Aktivitäten; Hinweis zum Aktivieren nach dem Wiederherstellen |

Alle Regeln mit Lösung stehen in [prompt_kurz.md](prompt_kurz.md).

## Wichtig

- Die Prüfung findet bekannte Fehler, garantiert aber keinen fehlerfreien Kurs. Den wiederhergestellten Kurs bitte
  einmal aus Sicht einer Schülerin oder eines Schülers ansehen.
- Keine personenbezogenen Daten in KI-Chats hochladen: Kurssicherungen immer ohne Nutzerdaten erstellen.

## Für Entwicklerinnen und Entwickler

- Tests: `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/pytest`
- Plugin-Liste und Vorlage aus einer Moodle-5.2-Umgebung (docker_mbsmoodle_dev) neu erzeugen:
  `moodle/refresh.sh ~/docker_mbsmoodle_dev_502`, danach `python3 build.py` und die Tests.
- Regeln: `mbzcheck/rules.py`; Konzept: `docs/specs/`; Umsetzungspläne: `docs/plans/`.
````

- [ ] **Step 2: Update the spec**

In `docs/specs/2026-12-14-mbz-check-design.md`:
- Replace the tree in section "Location" with the file structure of this plan plus the part-1 files (`validate_mbz.py`, `mbzcheck/`, `tests/`, `docs/`).
- Components table: `export_whitelist.php` → `moodle/export_whitelist.php`; add rows `moodle/build_template.php` (builds the template course with the data generators and backs it up without user data), `moodle/check_restore.php` (restores a .mbz and checks AI Feedback config, Cloze grading, badge criterion, badge status, activity count), `moodle/refresh.sh`, `pack_mbz.py`; `build.py` row: "renders `prompt_kurz.md` and `mbz-check-skill.zip` from `prompt/prompt_kurz.template.md`, `skill/SKILL.template.md`, `mbzcheck/rules.py`, `whitelist.json` and `template.mbz`; both outputs are committed for download and checked by a test"; `skill/` row: "`SKILL.template.md`; the zip contains `SKILL.md`, `validate_mbz.py`, `mbzcheck/`, `pack_mbz.py`, `whitelist.json`, `template.mbz`. No separate full plugin skeletons: Claude unpacks `template.mbz`."
- Remove all mentions of `dist/`.

- [ ] **Step 3: Final checks**

Run: `.venv/bin/pytest -q && python3 build.py --check && git status --short`
Expected: `77 passed`, exit 0, only `README.md` and the spec modified.

- [ ] **Step 4: Commit and push**

```bash
git add README.md docs/specs/2026-12-14-mbz-check-design.md
git commit -m "Add German README for teachers"
git push
```

- [ ] **Step 5: Hand-over checklist for the user (manual, claude.ai)**

These checks need a Claude account with code execution and cannot run here. Give the user this list:
1. Upload `mbz-check-skill.zip` as a skill and enable it.
2. New chat, upload `Mathe_7_Kurs_V5.mbz`, write „Bitte prüfen“. Expected: Claude runs the validator, explains QB-01/QB-02 for the three Lückentext questions and offers a repair; after the repair a second run reports no errors.
3. New chat: „Erstelle einen kleinen Kurs Mathe 7 mit einer Aufgabe mit KI-Feedback im Übungsmodus und einem Test.“ Expected: Claude builds the course from `template.mbz`, the validator shows no errors, and the reply mentions BDG-03 only if a badge was kept.
4. Restore the course from step 3 on dev_502 or a test system and open the assignment as a student.
5. Paste `prompt_kurz.md` into a chat without the skill and repeat step 2 – expect a table naming the Cloze problem (less reliable).
