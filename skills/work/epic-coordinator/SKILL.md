---
name: epic-coordinator
description: Coordinate an epic that spans several repos. It starts a background session for each task that the user picks. A script checks every epic PR and prints only the changes; the coordinator passes blockers to the repo sessions, updates the epic page, and keeps the epic's Claude Code usage next to its estimate. Run as `/epic-coordinator <epic> new` after the epic page exists (it writes epic.json and runs the first check), `/epic-coordinator <epic> dispatch <task>...` to start the sessions of those tasks, `/epic-coordinator <epic>` for the full status at any time, `/epic-coordinator <epic> start` to check every 30 minutes in the working hours, `/epic-coordinator <epic> stop`, or `/epic-coordinator <epic> cost` for the cost table.
disable-model-invocation: true
model: sonnet
---

# Epic coordinator

The first argument is the epic, a kebab-case name such as `new-checkout`. It is also the name of the epic's folder in `$EPICS_DIR` (default `~/dev/docs/epics`). A second argument `new`, `dispatch`, `start`, `stop` or `cost` selects a mode below. Without one, run the steps.

The coordinator reads, reports and passes on facts. It writes only `state.json`, through the scripts, and the `status` and `usage` documents of the epic page. Code, commits, pushes, merges and replies on PRs belong to the repo sessions and the user.

The epic's folder holds `epic.md` (the notes, from the `epic-page` skill) and `epic.json` (the config), which people edit, and `state.json`, which only the scripts write. The scripts are in this skill's `scripts/` folder, and each one's docstring gives its options and output.

## Steps

1. **Check.** If this turn already ran `check.py`, use that output, because a second run prints no change. Otherwise run `python3 scripts/check.py <epic> --summary`. If the output is only `No change since ...` or `Outside working hours.`, write that line and stop.

2. **Pass on the blockers.** For each `BLOCKER` line, run `python3 scripts/pr-status.py <repo> <number> --owner <owner>` with the owner from `epic.json`. Then run `ListAgents`, and use `SendMessage` to send the repo's session one message with facts only: the PR link, the blocker and the short cause. Pick the session in this order:
   1. A session whose name carries the repo name and the PR number, for example `service-pr2-steward`.
   2. A session whose name carries the repo name and `steward`.
   3. The only session whose name carries the repo name, such as the one that `dispatch` named `<epic>-task-2-service`.

   If none matches, or several match the same rule, put the blocker in the report.

3. **Write the statuses.** For each `STATUS task-N` line, `db_get` `status/task-N` on the epic page, then `db_write` `{"s": "<status>"}` with its `ifVersion`.

4. **Write the price**, for a `USAGE due` line:
   1. Run `python3 scripts/cost.py <epic> --db`.
   2. `db_get` `usage/current`, then `db_write` the printed document there with `op: set` and its `ifVersion`.
   3. Run `python3 scripts/check.py <epic> --usage-done`.

5. **Report**, one line each, grouped by task: the `NEW`, `CHANGE`, `SOLVED` and `NUDGE` lines, and the blockers that you could not pass on. After a manual run, add the `Status:` block of `check.py` as it is.

## Modes

**`dispatch`:** the task numbers follow, such as `dispatch 2 3`.
1. Without a number, run `python3 scripts/dispatch.py <epic>`, show the tasks and their sessions, ask which to start, and stop. Never pick a task yourself.
2. Otherwise run `python3 scripts/dispatch.py <epic> <task>...`. It starts one background session for each repo of the task and holds back what is above the limit of open sessions.
3. Report its lines. For `Workspace not trusted`, the user runs `claude` once in that repo and accepts the prompt. Tell the user that `claude agents` shows the sessions and the ones that wait for an answer.
4. Stop there. Do not wait for the sessions or read their output: the check finds their PRs, by the ticket key.

**`cost`:** run `python3 scripts/cost.py <epic>` and show its table. Do nothing else.

**`start`:**
1. Run `scripts/schedule.sh <epic> start` and report its line. launchd then runs `tick.sh` every 30 minutes. A tick with a change starts a fresh headless Sonnet session, and so does the first tick of a day, for the price. Any other tick costs no model call.
2. Tell the user to read `tick.log` in the epic's folder after the first tick with a change. If the run stopped on a permission, the user allows that tool for the run.
3. Only if the script exits 3 (no launchd), use a session job. Read `hours` from `epic.json`, for example `[10, 16]`. Run `CronList`, and stop if a job for this epic exists. Create the job with `CronCreate`, `recurring: true`:
   - cron: `7,37 <first hour>-<last hour minus 1> * * 1-5`, for example `7,37 10-15 * * 1-5`.
   - prompt: `Run python3 ~/.claude/skills/epic-coordinator/scripts/check.py <epic> --cron. If it prints only 'No change since' or 'Outside working hours.', stop. Otherwise run /epic-coordinator <epic>.`

   Tell the user that each tick of a session job reads the whole session context, and that the job ends after 30 days or when the session closes.

**`stop`:** run `scripts/schedule.sh <epic> stop`. Also run `CronList`, then `CronDelete` on a job whose prompt names this epic.

**`new`:** the `epic-page` skill makes the folder, `epic.md` and the page first, in the user's session with its model. If `epic.md` does not exist, tell the user to ask for a new epic page, and stop.
1. If `epic.json` exists, report it and stop.
2. Read `epic.md` for the Jira key, the tasks, their repos and the Artifact slug. Ask the user for the GitHub owner and the estimate if the notes do not give them.
3. Write `epic.json` in the shape below.
4. Add this line to the "The page" section of `epic.md`: "Price: the `epic-coordinator` skill writes the used price to `usage/current`."
5. Run the steps once. The first check reports every PR and writes `state.json`.
6. Tell the user that step 4 writes the used price on each day with a check, by hand or after `start`. Until the first one the page shows "not measured yet". To write the price at any other time, do step 4.

## `epic.json`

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
  "parallel": 3,
  "extra_sessions": []
}
```

- `estimate` is the cost range in dollars, not a date. Give no estimate of the time to production.
- `tasks`: the check works out a task's status from the PRs in its repos. In a repo that two tasks share, nothing tells whose PR is whose. The check then prints `NUDGE task-N status-by-hand` in place of a status, and the user sets it on the page.
- `parallel`: how many sessions of the epic `dispatch` keeps open at once, 3 if left out. Every open session uses tokens, and its PR needs a review.
- `extra_sessions`: the IDs of sessions that `cost.py` misses, on request. Their replies then count for the epic.
