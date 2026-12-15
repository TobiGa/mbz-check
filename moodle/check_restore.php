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
