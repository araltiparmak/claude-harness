#!/bin/zsh
# shellcheck shell=bash
# One scheduled tick of the epic coordinator. Run it from cron or launchd.
# Usage: tick.sh <epic>
# The script runs check.py. A quiet tick costs no model call.
# If something changed, it starts a fresh headless Claude session with the check output.
# Each tick starts with an empty context, so the context never grows.
set -u
epic="${1:?usage: tick.sh <epic>}"
dir="$HOME/.claude/skills/epic-coordinator/scripts"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

out="$(python3 "$dir/check.py" "$epic" --cron 2>&1)"
case "$out" in
  "No change since"*|"Outside working hours."*) exit 0 ;;
esac

log="${EPICS_DIR:-$HOME/dev/docs/epics}/$epic/tick.log"
{
  echo "=== $(date '+%F %T') ==="
  claude -p --model sonnet --permission-mode acceptEdits \
    "check.py already ran for this tick. Do not run it again. Its output is below.
Run the steps of /epic-coordinator $epic from step 2 on, with this output.

$out"
} >> "$log" 2>&1
