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
 * Exports the plugins installed on this Moodle site as whitelist.json for mbz-check.
 *
 * Usage (inside the webserver container): php export_whitelist.php --output=/tmp/whitelist.json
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

[$options] = cli_get_params(['output' => '', 'help' => false], ['h' => 'help']);
if ($options['help'] || $options['output'] === '') {
    cli_writeln('Usage: php export_whitelist.php --output=/path/to/whitelist.json');
    exit($options['help'] ? 0 : 1);
}

$types = ['mod', 'block', 'format', 'qtype', 'assignsubmission', 'assignfeedback', 'availability'];
$plugins = [];
foreach ($types as $type) {
    $plugins[$type] = [];
    foreach (core_plugin_manager::instance()->get_plugins_of_type($type) as $name => $info) {
        $plugins[$type][$name] = [
            'version' => (int) $info->versiondb,
            // Null means the plugin type cannot be disabled.
            'enabled' => $info->is_enabled() !== false,
            'standard' => $info->is_standard(),
        ];
    }
    ksort($plugins[$type]);
}

// Same list as badge::get_accepted_criteria() for BADGE_TYPE_COURSE.
$criteria = [
    BADGE_CRITERIA_TYPE_OVERALL,
    BADGE_CRITERIA_TYPE_ACTIVITY,
    BADGE_CRITERIA_TYPE_MANUAL,
    BADGE_CRITERIA_TYPE_COURSE,
    BADGE_CRITERIA_TYPE_BADGE,
];
if (\core_competency\api::is_enabled()) {
    $criteria[] = BADGE_CRITERIA_TYPE_COMPETENCY;
}

$whitelist = [
    'generated' => \core\di::get(\core\clock::class)->now()->format(DATE_ATOM),
    'release' => $CFG->release,
    'backup_version' => (int) backup::VERSION,
    'course_badges_enabled' => !empty($CFG->enablebadges) && !empty($CFG->badges_allowcoursebadges),
    'course_badge_criteria' => $criteria,
    'plugins' => $plugins,
];
file_put_contents($options['output'], json_encode($whitelist, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . "\n");
cli_writeln("Wrote {$options['output']}: Moodle {$CFG->release}, " . count($plugins['mod']) . ' activity types.');
