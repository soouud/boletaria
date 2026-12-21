#!/usr/bin/env bash
# Installs a daily automated weather sync + forecast audit job for Boletaria
# (06:30 local time) using macOS launchd (LaunchAgent) or Linux crontab.
#
# Usage:
#   ./scripts/install_daily_weather_sync.sh           # install (macOS launchd or Linux cron)
#   ./scripts/install_daily_weather_sync.sh --print   # preview config without installing
#   ./scripts/install_daily_weather_sync.sh --remove  # uninstall job

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

SYNC_SCRIPT="${PROJECT_ROOT}/scripts/sync_weather_store.py"
AUDIT_SCRIPT="${PROJECT_ROOT}/scripts/audit_forecast_snapshots.py"
LOG_FILE="${PROJECT_ROOT}/data/weather_sync.log"
RUNNER_SCRIPT="${PROJECT_ROOT}/scripts/run_daily_weather_job.sh"
LABEL="com.boletaria.weather-sync"
PLIST_PATH="${HOME}/Library/LaunchAgents/${LABEL}.plist"

MODE="${1:-install}"

cat > "${RUNNER_SCRIPT}" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "${PROJECT_ROOT}"
echo "=== [\$(date -u '+%Y-%m-%dT%H:%M:%SZ')] Boletaria daily weather sync ==="
"${PYTHON_BIN}" "${SYNC_SCRIPT}" --lookback 35 --forecast-days 14
if [[ -f "${AUDIT_SCRIPT}" ]]; then
  "${PYTHON_BIN}" "${AUDIT_SCRIPT}"
fi
EOF
chmod +x "${RUNNER_SCRIPT}"

if [[ "$(uname -s)" == "Darwin" ]]; then
  PLIST_CONTENT="<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key>
  <string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>${RUNNER_SCRIPT}</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${PROJECT_ROOT}</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>6</integer>
    <key>Minute</key>
    <integer>30</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>${LOG_FILE}</string>
  <key>StandardErrorPath</key>
  <string>${LOG_FILE}</string>
  <key>RunAtLoad</key>
  <false/>
</dict>
</plist>"

  if [[ "${MODE}" == "--print" ]]; then
    echo "macOS LaunchAgent plist (${PLIST_PATH}):"
    echo "${PLIST_CONTENT}"
    exit 0
  fi

  if [[ "${MODE}" == "--remove" ]]; then
    launchctl unload "${PLIST_PATH}" 2>/dev/null || true
    rm -f "${PLIST_PATH}"
    echo "Removed macOS LaunchAgent: ${LABEL}"
    exit 0
  fi

  mkdir -p "${HOME}/Library/LaunchAgents"
  printf "%s\n" "${PLIST_CONTENT}" > "${PLIST_PATH}"
  launchctl unload "${PLIST_PATH}" 2>/dev/null || true
  launchctl load "${PLIST_PATH}"
  echo "Installed macOS LaunchAgent: ${LABEL} (daily 06:30 -> ${LOG_FILE})"
else
  CRON_LINE="30 6 * * * /bin/bash \"${RUNNER_SCRIPT}\" >> \"${LOG_FILE}\" 2>&1 # ${LABEL}"
  if [[ "${MODE}" == "--print" ]]; then
    echo "Linux crontab entry:"
    echo "${CRON_LINE}"
    exit 0
  fi
  if [[ "${MODE}" == "--remove" ]]; then
    (crontab -l 2>/dev/null | grep -v "${LABEL}") | crontab - || true
    echo "Removed crontab job: ${LABEL}"
    exit 0
  fi
  (crontab -l 2>/dev/null | grep -v "${LABEL}"; echo "${CRON_LINE}") | crontab -
  echo "Installed crontab job: ${LABEL} (daily 06:30 -> ${LOG_FILE})"
fi
