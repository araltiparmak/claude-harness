---
name: epic-coordinator
description: Coordinate an epic that spans several repos. A script checks every epic PR and prints only the changes; the coordinator passes blockers to the repo sessions, updates the epic page, and keeps the epic's Claude Code usage next to its estimate. Run as `/epic-coordinator <epic> new` after the epic page exists (it writes epic.json and runs the first check), `/epic-coordinator <epic>` for the full status at any time, `/epic-coordinator <epic> start` to check every 30 minutes in the working hours, `/epic-coordinator <epic> stop`, or `/epic-coordinator <epic> cost` for the cost table.
disable-model-invocation: true
model: sonnet
---

# Epic coordinator

The first argument is the epic name in kebab case, for example `new-checkout`. The epic name is also the folder name in the epics folder. The epics folder is `$EPICS_DIR`, default `~/dev/docs/epics`. A second argument `new`, `start`, `stop` or `cost` selects a mode below; without it, run the steps. The scripts do the mechanical work and print short results. The coordinator does what needs judgement or a tool that a script cannot call. It reads, reports and passes on facts. The repo sessions and the user change code and PRs.

## Files

In `<epics folder>/<epic>/`:
- `epic.md`: the epic notes, from the template of the `epic-page` skill. People and sessions edit it.
- `epic.json`: the config. It holds the tickets, the tasks with their repos, the epic estimate, the working hours, the Artifact slug and `extra_sessions`. People edit it.
- `state.json`: the scripts' memory. Do not edit it.

The scripts are in this skill's `scripts/` folder:
- `check.py <epic>`: the PR check. Its docstring lists the output lines.
- `pr-status.py <repo> <number> --owner <owner>`: the open items of one PR, with the failed CI log lines, the open threads, and the Sonar findings when the `sonar` skill is installed and the repo is in `~/dev/<repo>`.
- `schedule.sh <epic> start|stop|status`: the launchd job that runs `tick.sh` every 30 minutes. A quiet tick runs only `check.py` and costs no model call. A tick with a change starts a fresh headless Sonnet session and appends to `tick.log`.
- `cost.py <epic>`: it uses the `worklog` skill. The Claude Code usage of the whole epic and of the coordinator. It gives no cost for each task, because one session often works on several tasks. `--db` prints the page document.

## Start and stop

**`start`:**
1. Run `scripts/schedule.sh <epic> start`. Report its line.
2. Tell the user to read `tick.log` in the epic folder after the first tick with a change. If the run stopped on a permission, the user allows that tool for the run.
3. Only if the script exits 3 (no launchd): use a session job. Read `hours` from `epic.json`, for example `[10, 16]`. Run `CronList`, and stop if a job for this epic exists. Create the job with `CronCreate`, `recurring: true`:
   - cron: `7,37 <first hour>-<last hour minus 1> * * 1-5`, for example `7,37 10-15 * * 1-5`.
   - prompt: `Run python3 ~/.claude/skills/epic-coordinator/scripts/check.py <epic> --cron. If it prints only 'No change since' or 'Outside working hours.', stop. Otherwise run /epic-coordinator <epic>.`
   - Tell the user that each tick of a session job reads the whole session context, and that the job ends after 30 days or when the session closes.

**`stop`:** run `scripts/schedule.sh <epic> stop`. Also run `CronList`, then `CronDelete` on a job whose prompt names this epic.

**`cost`:** run `python3 scripts/cost.py <epic>` and show its table. Do nothing else.

## A new epic (`new`)

The `epic-page` skill creates the epic first: the folder, `epic.md` and the page, in the user's session with its model. If `<epics folder>/<epic>/epic.md` does not exist, tell the user to ask for a new epic page first, and stop.

1. Read `epic.md` for the Jira key, the tasks, their repos and the Artifact slug. Ask the user for the GitHub owner and the estimate if the notes do not give them.
2. Make `epic.json` in the epic folder from the shape below. If it exists, report it and stop.
3. Add this line to the "The page" section of `epic.md`: "Price: the `epic-coordinator` skill writes the used price to `usage/current`."
4. Run `/epic-coordinator <epic>` once. The first run reports every PR and writes `state.json`.
5. Tell the user how the price gets on the page (see The price).

Shape of `epic.json`:

```json
{
  "epic": "<epic>",
  "owner": "<GitHub user or org of the repos>",
  "tickets": ["<epic key>", "<ticket key of the PRs>"],
  "since": "<yyyy-mm-dd>",
  "hours": [10, 16],
  "artifact": "<slug>",
  "estimate": [<low>, <high>],
  "tasks": { "1": { "name": "<task>", "repos": ["<repo>"] } },
  "extra_sessions": []
}
```

`estimate` is the cost range in dollars, not a date. Give no estimate of the time to production.

### The price

The page shows the used price from the document `usage/current`. Only the coordinator writes it, in step 4 of Steps. The check runs only when a job runs it: `/epic-coordinator <epic> start`. Without a job the page shows "not measured yet". To write the price at once, run `python3 ~/.claude/skills/epic-coordinator/scripts/cost.py <epic> --db`, then write the result to `usage/current` with `db_write`.

## Steps

1. If this turn already ran `check.py`, use that output, because a second run prints no change. Otherwise run `python3 scripts/check.py <epic> --summary`. Only the cron run uses `--cron`, which stops outside the working hours. If the output is only `No change since ...` or `Outside working hours.`, write that line and stop.

2. For each `BLOCKER` line, run `pr-status.py` for that PR with `--owner` from `epic.json`, then tell the repo session:
   - Run `ListAgents`. Pick the session in this order:
     1. A session whose name carries the repo name and the PR number, for example `service-pr2-steward`.
     2. A session whose name carries the repo name and `steward`.
     3. The only session whose name carries the repo name.
   - Send it one message with `SendMessage`: the PR link, the blocker, and the short cause from `pr-status.py`. Send facts only.
   - If no session matches, or several sessions match the same rule, put the blocker in the report.

3. For each `STATUS task-N` line, write the new status to the epic page: `db_get` `status/task-N`, then `db_write` with `{"s": "<status>"}` and its `ifVersion`.

4. For a `USAGE due` line:
   1. Run `python3 scripts/cost.py <epic> --db`.
   2. Run `db_get` on `usage/current` to get its version.
   3. Write the printed document to `usage/current` with `db_write`, `op: set`, and that `ifVersion`.
   4. Run `python3 scripts/check.py <epic> --usage-done`.

5. Report, one line each, grouped by task:
   - The `NEW`, `CHANGE`, `SOLVED` and `NUDGE` lines.
   - The blockers that you could not pass to a session.
   - After a manual run, the `Status:` block of `check.py`, as it is.

## On request

- **A session that the cost misses:** add its ID to `extra_sessions` in `epic.json`. Its replies then count for the epic.

## Limits

The coordinator writes only these items:
- `state.json`, through the scripts.
- The `status` and `usage` documents of the epic page.

Code, commits, pushes, merges and replies on PRs belong to the repo sessions and the user.
