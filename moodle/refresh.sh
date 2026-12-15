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
