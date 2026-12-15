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
    $record = ['course' => $course->id, 'section' => 3, 'name' => "Beispiel {$name}"];
    if ($name === 'hvp') {
        // The generator's fake test library does not exist on mebis, so restore would lose the content type.
        $libraries = $DB->get_records('hvp_libraries', ['machine_name' => 'H5P.Blanks', 'runnable' => 1],
            'major_version DESC, minor_version DESC', 'id', 0, 1);
        if (!$libraries) {
            cli_error('The H5P library H5P.Blanks is not installed.');
        }
        $record['main_library_id'] = reset($libraries)->id;
        $record['json_content'] = json_encode(['text' => '<p>Fülle die Lücke aus.</p>', 'questions' => ['<p>2 + 3 = *5*</p>']]);
    }
    try {
        $generator->create_module($name, $record);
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
