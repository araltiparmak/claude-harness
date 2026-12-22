---
name: worklog
description: One-page report of how you use Claude Code and what the work was, with time and cost per Jira ticket, pull request and review. /worklog share leaves out the costs; /worklog context lists what loads into every session and what of it is unused.
disable-model-invocation: true
---

# Worklog

Arguments passed: $ARGUMENTS

When the first argument is `context`, follow Context. Otherwise the period is empty for this month, `last-month` when the arguments ask for last month (in any language), or a first day such as `2026-07-01`; add `--share` when they include `share`.

1. Run `python3 ${CLAUDE_SKILL_DIR}/worklog.py prepare [period] [--share]`. When its last line starts with `Page:`, there was nothing to decide and the report is written: go to step 4.
2. Decide, from the lines it printed alone:
   - For every session under "Sessions without a ticket", a key: one the output names, when the session's title, prompt, repo or branch clearly matches it, else `-`. A single issue in progress that day is a strong hint: take it when nothing in the session points elsewhere. A personal, general or unclear session gets `-`, which leaves it in Other work for good.
   - For each ticket that cost $1 or more, or that you just gave a session, a note: one sentence on what was done, from its pull request and session titles, in the past tense and plain words, the outcome first, at most 20 words, without the cost. A note already there stays when it still fits.
3. Save the choices and write the report in one Bash call, leaving out a command that has nothing to save:
   `cd ${CLAUDE_SKILL_DIR} && python3 worklog.py map SESSION KEY [SESSION KEY...] && python3 worklog.py note KEY "sentence" [KEY "sentence"...] && python3 worklog.py report [period] [--share]`
4. Pass on the lines the report printed, with the sessions you mapped and their tickets, and how many notes you wrote. The page is open in the browser; leave it unread.

The choices are in `mapped.json` and `notes.json` in `<DEV_DIR>/worklog`; removing a line there undoes it.

## Share

With `share`, the page is `share.html`: the work, outcomes and time, without costs. Read the file named after `Page:`, publish it by its path (icon `chart`) and give the link. `<DEV_DIR>/worklog/share.json` keeps the artifact's URL so that the link stays the same: when it has one, publish a new version of that artifact, else save the new URL there. The page is private until the user shares it.

## Questions

For setup, or a page that misses pull requests, tickets or sessions, run `python3 ${CLAUDE_SKILL_DIR}/worklog.py check` and pass on its lines; `README.md` has the steps. For why a session landed where it did, read the docstrings of `collect`, `ticket` and `Jira.pick` in `worklog.py`; for a measure or a tip, `measures` and `TIPS`.

## Context

Run `python3 ${CLAUDE_SKILL_DIR}/worklog.py context [days]`, with the days from the arguments, and show its output as printed, in a code block: the table, then what turns each unused item off. Items marked `new` are too young to judge.

Turn an item off only when the user then names it; a new session starts without it.
