---
name: context-report
description: Reports what loads into every Claude Code session (skills, plugins, MCP servers and claude.ai connectors), the tokens each adds, how often recent sessions used it, and where to turn each one off. Use when the user types /context-report, optionally with a number of days.
disable-model-invocation: true
---

Arguments passed: $ARGUMENTS

The report reads `~/.claude` and the session transcripts and changes nothing. It needs the `worklog` skill next to this one, for `inventory.py`.

## Step 1: Run the report

Run `python3 context-report.py [days]` (this skill's folder), with the number of days from the arguments (default 90). Pass nothing else.

## Step 2: Answer

1. Show the table as the script printed it, in a code block.
2. Under it, name the three to five unused items that cost the most tokens, and the total the summary line gives.
3. Say that items marked `new` are too young to judge.
4. For each item named, give the line from "Where to remove an unused item" that fits its kind, with the real name in place of `<name>`.

Change no file and remove nothing unless the user then asks for a named item. Then make that change in the user's settings (with claude-harness: `claude/settings.json`, then `scripts/update/update.sh`), and say that a new session starts without it.
