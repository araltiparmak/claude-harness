#!/bin/zsh
# shellcheck shell=bash
# Starts, stops or shows the launchd job that runs tick.sh for one epic every 30 minutes.
# Usage: schedule.sh <epic> start|stop|status
# A quiet tick runs only check.py and costs no model call. check.py stops outside the working hours.
# macOS only. Without launchctl the script exits 3, and the caller uses a session job instead.
set -u
epic="${1:?usage: schedule.sh <epic> start|stop|status}"
cmd="${2:?usage: schedule.sh <epic> start|stop|status}"
command -v launchctl >/dev/null || { echo "No launchctl on this machine."; exit 3; }

epics="${EPICS_DIR:-$HOME/dev/docs/epics}"
folder="$epics/$epic"
[[ -f "$folder/epic.json" ]] || { echo "No epic.json in $folder."; exit 1; }
# The old name of the skill stays here, so that stop still finds a job started before the rename.
label="com.user.epic-coordinator.$epic"
plist="$folder/com.user.epic-coordinator.plist"
domain="gui/$(id -u)"
tick="$(cd -P "$(dirname "$0")" && pwd -P)/tick.sh"

loaded() { launchctl print "$domain/$label" >/dev/null 2>&1; }

case "$cmd" in
  start)
    if loaded; then echo "Already running: $label"; exit 0; fi
    cat > "$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>
    <string>/bin/zsh</string>
    <string>$tick</string>
    <string>$epic</string>
  </array>
  <key>EnvironmentVariables</key><dict><key>EPICS_DIR</key><string>$epics</string></dict>
  <key>StartInterval</key><integer>1800</integer>
  <key>StandardErrorPath</key><string>$folder/tick.err</string>
</dict></plist>
EOF
    launchctl bootstrap "$domain" "$plist" && echo "Started: $label, every 30 minutes. Log: $folder/tick.log"
    ;;
  stop)
    if ! loaded; then echo "Not running: $label"; exit 0; fi
    launchctl bootout "$domain/$label" && echo "Stopped: $label"
    ;;
  status)
    if loaded; then echo "Running: $label"; else echo "Not running: $label"; fi
    ;;
  *) echo "usage: schedule.sh <epic> start|stop|status"; exit 2 ;;
esac
