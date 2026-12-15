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
 * Plugin versions come from this site. With --preset, the enabled state of each plugin and the badge and
 * competency settings are taken from an admin preset export of production (tool_easyconfig config.xml).
 *
 * Usage: see moodle/refresh.sh, or inside the webserver container:
 *   php export_whitelist.php --output=/tmp/whitelist.json [--preset=/var/www/html/mbsconfig/tool_easyconfig/config/config.xml]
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

[$options] = cli_get_params(['output' => '', 'preset' => '', 'help' => false], ['h' => 'help']);
if ($options['help'] || $options['output'] === '') {
    cli_writeln('Usage: php export_whitelist.php --output=/path/to/whitelist.json [--preset=/path/to/config.xml]');
    exit($options['help'] ? 0 : 1);
}

$preset = null;
if ($options['preset'] !== '') {
    $preset = simplexml_load_file($options['preset']);
    if ($preset === false || !isset($preset->PLUGINS)) {
        cli_error("{$options['preset']} is not an admin preset with a PLUGINS section.");
    }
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
    if ($preset === null) {
        continue;
    }
    $presetstates = $preset->PLUGINS->{strtoupper($type)};
    foreach ($plugins[$type] as $name => $plugin) {
        $state = $presetstates->{strtoupper($name)};
        if (count($state) === 0) {
            cli_problem("{$type}_{$name} is missing in the preset, keeping the local state.");
            continue;
        }
        $plugins[$type][$name]['enabled'] = (string) $state === '1';
    }
    foreach ($presetstates->children() as $name => $state) {
        if (!isset($plugins[$type][strtolower($name)])) {
            cli_problem("{$type}_" . strtolower($name) . ' is enabled in the preset but not installed here.');
        }
    }
}

// Same list as badge::get_accepted_criteria() for BADGE_TYPE_COURSE.
$criteria = [
    BADGE_CRITERIA_TYPE_OVERALL,
    BADGE_CRITERIA_TYPE_ACTIVITY,
    BADGE_CRITERIA_TYPE_MANUAL,
    BADGE_CRITERIA_TYPE_COURSE,
    BADGE_CRITERIA_TYPE_BADGE,
];
$coursebadges = !empty($CFG->enablebadges) && !empty($CFG->badges_allowcoursebadges);
$competencies = \core_competency\api::is_enabled();
if ($preset !== null) {
    $coursebadges = (string) $preset->ADMIN_SETTINGS->NONE->SETTINGS->ENABLEBADGES === '1'
        && (string) $preset->ADMIN_SETTINGS->NONE->SETTINGS->BADGES_ALLOWCOURSEBADGES === '1';
    $competencies = (string) $preset->ADMIN_SETTINGS->CORE_COMPETENCY->SETTINGS->ENABLED === '1';
}
if ($competencies) {
    $criteria[] = BADGE_CRITERIA_TYPE_COMPETENCY;
}

$whitelist = [
    'generated' => \core\di::get(\core\clock::class)->now()->format(DATE_ATOM),
    'release' => $CFG->release,
    'backup_version' => (int) backup::VERSION,
    'enabled_source' => $preset === null ? 'this site' : "{$preset->NAME} ({$preset->SITE_URL}, {$preset->MOODLE_RELEASE})",
    'course_badges_enabled' => $coursebadges,
    'course_badge_criteria' => $criteria,
    'plugins' => $plugins,
];
file_put_contents($options['output'], json_encode($whitelist, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . "\n");
cli_writeln("Wrote {$options['output']}: Moodle {$CFG->release}, " . count($plugins['mod']) . ' activity types.');
