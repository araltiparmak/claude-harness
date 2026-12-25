---
name: worklog
description: Writes a one-page report of the user's Claude Code habits (tokens, context, lines changed, tips, costliest sessions) and of the work (Jira tickets, pull requests, reviews, time and cost), and with share publishes it as a private Artifact link; with context lists what loads into every session and what of it is unused. Use only when typed as /worklog, optionally with week, last-month, a date, share or context.
disable-model-invocation: true
---

# Worklog

Arguments passed: $ARGUMENTS

Run every command as `python3 ~/.claude/skills/worklog/worklog.py ...`, from any folder. Below, `worklog.py` means that path.

When the first argument is `context`, follow Context at the end and nothing else.

1. Run `worklog.py prepare [period]`. When its last line starts with `Page:`, there was nothing to decide and the report is written: skip steps 2 to 4. Otherwise it prints compact JSON:
   - `sessions`: the sessions that the rules gave no ticket and that no earlier `map` call saw, with id, date, repo, cost, branches (only non-default ones), title and the start of the first prompt.
   - `in_progress`: `{date: {key: summary}}`, the Jira issues the user had in progress on the days of those sessions.
   - `tickets`: the period's tickets with key, summary, cost and `children` (sub-tasks, an epic's stories and saved parents). A ticket that needs a note also has `note` (the current one, maybe empty), `hours`, `repos`, `pull_requests` and `sessions` (titles).
   - `assigned`: `{key: summary}`, the other Jira issues assigned to the user and updated in the period.
2. Map: for each session, choose a key from `tickets` (or one of its children) or `assigned` only when its title, prompt, repo or branch clearly matches. A single `in_progress` issue on its date is a strong hint, not proof: take it when nothing in the session points elsewhere. Give `-` to a session that is personal, general or unclear; it stays in Other work, and `prepare` does not offer it again. Do not invent keys.
3. Notes: for each ticket that has a `sessions` list, plus each ticket you just mapped sessions to, write one sentence on what was done, from its pull request and session titles: past tense, plain words, the outcome first, at most 20 words, no cost, no guesses beyond those titles. Keep a current `note` that still fits: do not save it again.
4. Save and report in one Bash call. Leave out a command that has nothing to save:
   `worklog.py map SESSION KEY [SESSION KEY...] && worklog.py note KEY "sentence" [KEY "sentence"...] && worklog.py report [period]`

- period: empty for this month, `week` for this week (Monday to today), `last-month` when the arguments ask for last month (in any language), or a first day such as `2026-07-01`.
- Skip step 2 when `sessions` is empty or Jira gave no `tickets` and no `assigned`, and step 3 when no ticket needs a note.
- A session's `id` is the start of the full one, which is all `map` needs.
- `map` writes to `<DEV_DIR>/worklog-data/mapped.json`, and the page marks the mapped sessions. To undo one, remove its line from that file. `worklog.py prepare [period] --all` offers the `-` sessions again.
- `note` writes to `<DEV_DIR>/worklog-data/notes.json`, and the note shows at the top of the ticket's box.
- When the user says that two tickets are parent and child and Jira does not show it, run `worklog.py parent CHILD PARENT [CHILD PARENT...]`. It writes to `<DEV_DIR>/worklog-data/parents.json`, and the child's work then shows in the parent's box.

The report writes the page, opens it and prints a few lines, the top tip among them. Pass those lines on with how many sessions you mapped and to which tickets, and how many notes you wrote; do not read the page.

Only when the arguments include `share`: publish the file printed after `Page:` with `publish_files` as `index.html` (icon `chart`), then give the link. Do not read the page: its bytes must not enter the context. Publish the whole file as the report wrote it; do not remove, shorten or redact any part. The script only writes the page; publishing is your step. Keep one link: `<DEV_DIR>/worklog-data/share.json` holds its artifact URL; when it has one, call `get_artifact` for its version and publish to that slug with `base_version`, otherwise publish a new one and write its URL there. It is private until the user shares it. Without `share`, only what `prepare` prints goes to the model; `worklog.py report` in a shell runs with no model and reuses the mappings and notes saved before.

When the user asks about setup, or the page misses pull requests, tickets or sessions, run `worklog.py check` and pass on its lines. To set up or change the settings, ask the user to run `python3 ~/.claude/skills/worklog/worklog.py setup` in a separate terminal window; it asks questions, so it cannot run from the Bash tool or after `!` (neither gives it an input). `README.md` has the setup steps. When the user asks why a session landed where it did, read the docstrings of `collect`, `ticket`, `Jira.pick` and `Jira.top` in `tickets.py`; for what a measure or tip means, read `measures` and `TIPS` in `habits.py`.

## Context

Run `worklog.py context [days]`, with the days from the arguments, and show its output as printed, in a code block: the table, then what turns each unused item off. Items marked `new` are too young to judge.

Turn an item off only when the user then names it; a new session starts without it.
