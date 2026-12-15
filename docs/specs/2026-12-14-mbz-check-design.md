# mbz-check: checking and creating mebis-compatible MBZ files with AI

## Problem

Teachers in Bavaria use AI chatbots (mainly Claude on claude.ai) to create and modify Moodle
course backups (`.mbz`) and restore them on mebis. The generated files often restore without an
error but are subtly broken or misconfigured. This causes support requests. Confirmed cases:

- **Cloze numerical gaps** (`Mathe_7_Kurs_V5.mbz`, AI-generated): all 10 numerical subquestions
  of 3 Cloze questions store the answer as `5:0` (Cloze syntax "answer:tolerance") instead of
  `5`. Moodle splits this on save, the AI did not. On PHP 8.3 grading throws
  `TypeError: abs(): Argument #1 must be of type int|float, string given` as soon as a student
  answers (verified with `qtype_numerical_answer::within_tolerance()` in 5.2).
- **Badges pointing to deleted activities** (production backup of an AI-built course): 2 of 5
  badges use activity-completion criteria for course modules that are no longer in the course
  (old Sprint 4 activities replaced by a newly generated version). Such a badge can never be
  awarded; after restore the criterion becomes `module_` with an empty value.
- **AI Feedback not reaching students** (reported, no sample yet): derived from the code, see
  rules ASG-*.

## Audience and goal

Target group: **German teachers who build mebis courses with the help of an AI**. All
teacher-facing text (prompt, Skill answers, validator report, README) is German and avoids
Moodle-internal jargon where possible; rule IDs stay visible so support can refer to them.

1. A **short text prompt** (German) that every teacher can paste into any AI chatbot, so that
   newly created MBZ files are more likely to be correct and existing files can be roughly
   checked.
2. A **Claude Skill** for advanced users with a deterministic validator script and a valid
   template MBZ, which reliably detects (and where possible fixes) the known problems.

Success criterion: the validator reports every rule violation listed below on a mutated copy of
the template and on the regression fixtures, accepts the template itself, and the template
restores cleanly on the production version (5.2) with AI Feedback correctly configured.

Out of scope for v1: forum and H5P/hvp rules, question types other than numerical/Cloze, a
platform-side check during restore, distribution of the tool to teachers.

## Target platform

- Production: Moodle **5.2.6**, branch `master_502` (identical to `develop_502` in
  `~/docker_mbsmoodle_dev_502`). Backup `VERSION` = `2026042000`, `RELEASE` = `5.2`.
- Whitelist and template are always taken from the 5.2 environment, never from 5.3.

## Location

Own repository `mbz-check` (local: `~/mbz-check`, remote https://github.com/TobiGa/mbz-check).

```text
mbz-check/
  README.md                 German: what it is, how teachers use prompt, Skill and validator
  validate_mbz.py           entry point of the validator
  mbzcheck/                 validator package incl. rules.py
  pack_mbz.py               packs a course folder as .mbz
  build.py                  renders prompt_kurz.md and mbz-check-skill.zip
  prompt/prompt_kurz.template.md
  skill/SKILL.template.md
  prompt_kurz.md            generated, committed for download
  mbz-check-skill.zip       generated, committed for download
  whitelist.json            generated (moodle/refresh.sh)
  template.mbz              generated (moodle/refresh.sh)
  moodle/                   export_whitelist.php, build_template.php, check_restore.php, refresh.sh
  tests/                    pytest, synthetic course builder, template-based regression tests
  docs/specs/  docs/plans/
```

## Components

| Component | Purpose |
|---|---|
| `mbzcheck/rules.py` | Single source of truth for all rules: ID, severity, group, German title and fix hint. Has a version number. A Python module instead of YAML, because the validator must run with the standard library only. |
| `moodle/export_whitelist.php` | Moodle CLI script, run in dev_502. Writes `whitelist.json`: installed modules, blocks, course formats, question types, assign submission/feedback subplugins, availability conditions (each with plugin version from dev_502 and enabled state), badge criteria types; plus platform release and generation date. With `--preset=mbsconfig/tool_easyconfig/config/config.xml` the enabled states and the badge/competency settings are taken from the production admin preset, because dev differs from production. |
| `validate_mbz.py` | Python standard library only (runs in the claude.ai sandbox and locally). Reads `.mbz` (tar.gz or zip), checks all rules, prints a German report (rule ID, affected activity/question/badge, fix hint) or `--json`. Prints rules version, whitelist version and platform release. |
| `template.mbz` | Clean example course exported from dev_502 without user data. Contains one instance of every non-core module type on mebis (e.g. `board`, `learningmap`, `unilabel`, `mootimeter`, `aichat`, `kanban`, …), an assignment with online text submission and correctly configured AI Feedback, a quiz with a Cloze question incl. a numerical gap, and a badge with an activity-completion criterion. |
| `moodle/build_template.php` | Builds the template course with the data generators on dev_502 (hvp uses the installed `H5P.Blanks` library), backs it up without user data and deletes the course. |
| `moodle/check_restore.php` | Restores a .mbz on dev_502 and checks activity count, AI Feedback config, Cloze grading, badge criterion and badge status; deletes the course afterwards. |
| `moodle/refresh.sh` | Runs the three Moodle scripts in a docker_mbsmoodle_dev environment and writes `whitelist.json` and `template.mbz`. |
| `pack_mbz.py` | Packs an unpacked course folder as .mbz (relative paths, no `./` prefix); part of the Skill. |
| `build.py` | Renders `prompt_kurz.md` and `mbz-check-skill.zip` from `prompt/prompt_kurz.template.md`, `skill/SKILL.template.md`, `mbzcheck/rules.py`, `whitelist.json` and `template.mbz` (incl. compact XML skeletons of the non-core modules). Both outputs are committed for download; a test fails when they are outdated. Internal plugins (`qbank`, `missingtype`) are not listed. |
| `skill/` | `SKILL.template.md`. The zip contains the folder `mbz-check/` with `SKILL.md`, `validate_mbz.py`, `mbzcheck/`, `pack_mbz.py`, `whitelist.json` and `template.mbz`. No separate full plugin skeletons: Claude unpacks `template.mbz`. |

## Rules (v1)

E = error (breaks something), W = warning (works, but often not intended).

### Structure

| ID | Sev. | Rule |
|---|---|---|
| STR-01 | E | Archive is tar.gz or zip; `moodle_backup.xml` is in the archive root, not in a subfolder. |
| STR-02 | E | All XML files are well-formed UTF-8. |
| STR-03 | E | `moodle_backup.xml`: `format=moodle2`, `type=course`. |
| STR-04 | E | Contents list in `moodle_backup.xml` and folders match in both directions; each activity folder has `module.xml`, `<modname>.xml`, `grades.xml`, `inforef.xml`, `roles.xml`; each section folder has `section.xml`. |
| STR-05 | E | IDs consistent: `moduleid`/`sectionid`/`modulename` in `module.xml` and the `id` in `section.xml` match folder name and contents list. A section's `sequence` is not checked: restore starts every section with an empty sequence and appends the modules in the order of `moodle_backup.xml` (`restore_module_structure_step`). |
| STR-06 | E | `files.xml`, `files/<xx>/<contenthash>` and `inforef.xml` file references are consistent. |
| STR-07 | W | Backup contains users or user data (a new course should not). |
| STR-08 | W | `backup_version` > `2026042000` (newer than production; restore only warns). |

### Whitelist (from `whitelist.json`)

| ID | Sev. | Rule |
|---|---|---|
| WL-01 | E | Activity type is installed and enabled. |
| WL-02 | E | Block type is installed (otherwise silently dropped on restore). |
| WL-03 | E | Course format is installed. |
| WL-04 | E | Assign submission/feedback subplugin types are installed. |
| WL-05 | E | Availability condition types are installed. |
| WL-06 | W | Plugin version in the backup is newer than on production. |
| WL-07 | E | Question types are installed. |

### Assignment / AI Feedback

Background: `assign::get_assign_feedback_status_renderable()` shows feedback to students only if
the grade is visible (`gradevisible`): grade type "none", or an existing, non-hidden gradebook
grade. With marking workflow, feedback is shown only in state "released". AI Feedback reads its
runtime config from table `assignfeedback_aif`, which `feedback_utils::ensure_config_exists()`
lazily rebuilds from `assign_plugin_config` (`prompt`, `autogenerate`, `useintroattachments`,
`applyrubricgrades`). It only analyses online text and file submissions and is triggered by
`assessable_submitted` or `submission_updated` with status `submitted`.

| ID | Sev. | Rule |
|---|---|---|
| ASG-01 | E | `plugin_configs` contain an `enabled` entry for every submission/feedback type used. |
| ASG-02 | E | Grade ≠ none → `grades.xml` contains a `grade_item` with `itemmodule=assign`, `itemnumber=0`. Without it students never see feedback. |
| ASG-03 | W | `grade_item` `hidden` ≠ 0 → grade and feedback are hidden from students. |
| ASG-04 | E | AI Feedback enabled → `plugin_config` `prompt` (non-empty) and `autogenerate` exist. |
| ASG-05 | E | AI Feedback enabled → online text or file submission enabled. |
| ASG-06 | W | AI Feedback and `markingworkflow=1` → students see feedback only after "released" (teacher-reviewed mode). For practice mode set `markingworkflow=0`. |
| ASG-07 | W | AI Feedback `autogenerate=1` and `submissiondrafts=1` → feedback only after the student clicks "Submit assignment". |
| ASG-08 | W | `applyrubricgrades=1` without marking workflow or without a rubric definition in `grading.xml`. |
| ASG-09 | W | Dates inconsistent (`allowsubmissionsfromdate` ≤ `duedate` ≤ `cutoffdate`, `gradingduedate` ≥ `duedate`) or in the past. |

### Question bank (numerical and Cloze)

Background: on save, `qtype_multianswer_extract_question()` parses each Cloze gap with
`NUMERICAL_ALTERNATIVE_REGEX` and stores answer and tolerance separately. Restore and
`qtype_numerical::get_question_options()` take `question_answers.answer` unchanged, and
`qtype_numerical_answer::get_tolerance_interval()` calculates with it directly.

| ID | Sev. | Rule |
|---|---|---|
| QB-01 | E | Answer text of every numerical question and every Cloze numerical gap is a number (`.` as decimal separator) or `*`; never `answer:tolerance`. Fix: answer → number, tolerance → `numerical_record/tolerance`. |
| QB-02 | E | Every Cloze subquestion matches what Moodle 5.2 parses from its fragment `{n:TYPE:…}` in the subquestion `questiontext`: question type, answers, fractions, tolerances; the parent's `sequence` lists the subquestions in placeholder order `{#1}`, `{#2}`, …. |
| QB-03 | E | Quiz slots reference question bank entries that exist in `questions.xml`. |
| QB-04 | E | Quiz with completion "pass grade required" (`completionpassgrade=1`) → `gradepass` > 0 and ≤ maximum grade in `grades.xml`. |

### Restrictions / completion

| ID | Sev. | Rule |
|---|---|---|
| AVL-01 | E | `availability` JSON is valid (`op`, `c`, `showc`/`show`). |
| AVL-02 | E | References resolve inside the backup: course module IDs (completion conditions), grade items, groups/groupings. |
| AVL-03 | E | Completion condition → target activity has `completion` ≠ 0 and the course has `enablecompletion=1`. |
| AVL-04 | E | `completion=2` (automatic) has at least one criterion (`completionview`, `completionusegrade`, `completionsubmit`, module-specific criteria). |
| AVL-05 | W | Restriction can never be met (e.g. "until" date in the past, grade condition on an activity without grading). |

### Badges

Background: `award_criteria_activity::review()` checks the completion state of each referenced
course module; a missing module is never complete, so with aggregation "all" the badge is never
awarded. `restore_badges_structure_step::process_parameter()` maps modules via
`get_mappingid('course_module', …)`, which yields `false` for modules not in the backup.
`process_badge()` always restores badges with `BADGE_STATUS_INACTIVE`.

| ID | Sev. | Rule |
|---|---|---|
| BDG-01 | E | Activity criterion (`criteriatype=1`) references a course module that is not in the backup. |
| BDG-02 | E | Referenced activity has `completion=0`, or requires a pass grade without `gradepass` > 0. |
| BDG-03 | W | Backup contains badges: they are inactive after restore and must be activated by the teacher. |
| BDG-04 | W | Badge criterion type is not supported for course badges on mebis (from `whitelist.json`). |

## Short prompt (`prompt_kurz.md`)

German, generated by `build.py`, usable in any AI chatbot:

1. Role and target: "Moodle course for mebis (Moodle 5.2)"; list of allowed activity types
   (from the whitelist, shortened).
2. **Creating:** "If a template MBZ was uploaded, modify only that one." Rules in plain language,
   e.g. "Assignment with AI Feedback: prompt required, online text or file submission on;
   marking workflow off = students see feedback immediately", "Cloze numerical gap
   `{1:NUMERICAL:=5:0}` → answer `5`, tolerance `0`", "Badges only reference activities that
   exist in the course and have completion tracking".
3. **Structure of lesser-known plugins:** compact XML skeletons (top-level elements and required
   sub-elements) of the non-core modules and subplugins, extracted from `template.mbz`.
4. **Checking:** "Unpack the MBZ and check every rule; answer with a table rule | OK/problem |
   fix."
5. Note that the prompt is only a checklist; the Skill gives the reliable check.

## Skill workflow (`skill/SKILL.template.md`)

- Triggers: MBZ, Moodle/mebis course, create or check a course backup.
- Answers in German, addressed to teachers.
- **Create:** copy the template → edit the XML (using the activity folders of the template as models) → run
  `validate_mbz.py` → fix errors (max. 3 rounds) → return the MBZ and a short report.
- **Check:** run `validate_mbz.py` → explain findings in plain German → offer a corrected MBZ
  for automatically fixable errors (e.g. QB-01); otherwise explain the manual fix in Moodle
  (e.g. BDG-01: edit badge criteria, choose the current activity, activate the badge).

## Error handling

- The validator never crashes on broken input: each rule runs isolated; if a rule cannot be
  evaluated, it is reported as an error with the reason ("could not be checked because …").
- Unknown plugin types produce a WL error, not an exception.
- Exit codes: `0` no errors (warnings allowed), `1` errors found, `2` archive unreadable.

## Testing

- `pytest`: `template.mbz` passes without errors; for every rule one generated mutation of the
  template (e.g. remove the `grade_item` → ASG-02) triggers exactly that rule.
- Regression fixtures: small **synthetic** MBZ files derived from `template.mbz` that reproduce
  the confirmed cases (Cloze answer `5:0` → QB-01/QB-02; badge referencing a missing module →
  BDG-01). The original sample files are not committed: they contain real teacher content and
  user IDs from production.
- Integration (manual/CLI): restore `template.mbz` on dev_502 via
  `admin/cli/restore_backup.php`; verify AI Feedback config, that a student submission produces
  visible feedback in practice mode, that the Cloze gap grades correctly and that the badge is
  restored (inactive) with a valid criterion.
