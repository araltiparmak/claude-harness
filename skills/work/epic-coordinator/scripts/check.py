#!/usr/bin/env python3
"""The coordinator's check of one epic. It reads the epic's PRs from GitHub, compares them with the last run,
applies the blocker rules, and writes the new state. It prints only what changed, so a quiet run costs one line.

Usage: check.py <epic> [--cron] [--summary]
       check.py <epic> --usage-done
  --cron        the scheduled run: stop outside the working hours. A run without it runs at any time.
  --summary     after the changes, print the full status of every task and PR
  --usage-done  only record that the epic page got today's usage

Files, in $EPICS_DIR/<epic>/ (default ~/dev/docs/epics):
  epic.json   the config that people edit: tickets, tasks and their repos, hours, estimate
  state.json  this script's memory: the PRs, the open blockers and nudges, the task statuses, the last run

Output lines:
  No change since <time>.          nothing new; the caller stops
  Outside working hours.           only with --cron; the caller stops
  NEW repo#n <title>               a PR that the last run did not know
  CHANGE repo#n <what>             a PR whose state, draft flag, CI, review or base changed
  BLOCKER repo#n <kind> <detail>   a blocker that the last run did not report
  SOLVED repo#n <kind>             a blocker of the last run that is gone
  NUDGE <where> <kind> <what>      a step that is due, for the user
  STATUS task-N <old> -> <new>     a task status to write to the epic page
  USAGE due                        the daily usage update of the epic page is due; a quiet tick asks once a day
"""
import json
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from epic import EPICS, brief, config, gh, names_ticket, pull_request

STALE_THREAD = timedelta(hours=2)  # an open review thread with the reviewer's word last for this long needs the user
MERGEABLE_WAIT = 2  # seconds; GitHub works out a conflict only when asked, and first answers UNKNOWN
FIELDS = """state isDraft reviewDecision mergeable updatedAt baseRefName headRefName title url
commits(last:1){nodes{commit{statusCheckRollup{state}}}}
reviewThreads(first:100){nodes{isResolved path line comments(last:1){nodes{author{login} createdAt bodyText}}}}"""
CI = {"SUCCESS": "green", "FAILURE": "red", "ERROR": "red", "PENDING": "pending", "EXPECTED": "pending"}


def in_hours(cfg):
    now = datetime.now()
    start, end = cfg.get("hours", [10, 16])
    return now.weekday() < 5 and start <= now.hour < end


def repo_of(key):
    return key.split("#")[0]


def listing(cfg, repo):
    """{"repo#number": updatedAt} of the repo's newest 100 PRs, those whose title or branch names a ticket."""
    rows = json.loads(gh("pr", "list", "-R", f"{cfg['owner']}/{repo}", "--state", "all", "--limit", "100",
                         "--json", "number,title,headRefName,updatedAt"))
    return {f"{repo}#{r['number']}": r["updatedAt"] for r in rows
            if names_ticket(cfg, f"{r['title']} {r['headRefName']}")}


def waiting_threads(nodes, me):
    """The open review threads where someone else had the last word."""
    found = []
    for thread in nodes:
        for last in thread["comments"]["nodes"]:
            by = (last["author"] or {}).get("login", "?")
            if not thread["isResolved"] and by != me:
                found.append({"where": f"{thread['path']}:{thread['line']}", "by": by, "at": last["createdAt"],
                              "text": brief(last["bodyText"], 120)})
    return found


def snapshot(cfg, key, me, old):
    """What the state keeps of one PR. old is what it kept in the last run, or None."""
    repo, number = key.split("#")
    for wait in (MERGEABLE_WAIT, MERGEABLE_WAIT, 0):
        pr = pull_request(cfg["owner"], repo, number, FIELDS)
        if pr["state"] != "OPEN" or pr["mergeable"] != "UNKNOWN":
            break
        time.sleep(wait)
    else:  # still unknown: the last answer stands
        pr["mergeable"] = (old or pr)["mergeable"]
    rollups = [c["commit"]["statusCheckRollup"] for c in pr["commits"]["nodes"] if c["commit"]["statusCheckRollup"]]
    return {"title": pr["title"], "url": pr["url"], "state": pr["state"], "draft": pr["isDraft"],
            "review": pr["reviewDecision"] or "", "mergeable": pr["mergeable"],
            "ci": CI.get(rollups[0]["state"], "none") if rollups else "none",
            "base": pr["baseRefName"], "head": pr["headRefName"], "updatedAt": pr["updatedAt"],
            "threads": waiting_threads(pr["reviewThreads"]["nodes"], me)}


def kind(pr):
    return "draft" if pr["state"] == "OPEN" and pr["draft"] else pr["state"].lower()


def difference(key, old, new):
    """The NEW or CHANGE line of a PR, or no line."""
    if not old:
        return [f"NEW {key} {new['title']} ({kind(new)})"]
    changed = [f"{field} {old.get(field)} -> {new[field]}" for field in ("state", "draft", "ci", "review", "base")
               if old.get(field) != new[field]]
    return [f"CHANGE {key} {', '.join(changed)}"] if changed else []


def read_prs(cfg, repos, prs, me):
    """Brings prs up to date, and returns its NEW and CHANGE lines. An open PR is read on every run: GitHub leaves
    updatedAt as it is when a check finishes or the base branch moves."""
    lines = []
    for repo in repos:
        listed = listing(cfg, repo)
        still_open = [key for key, pr in prs.items() if repo_of(key) == repo and pr["state"] == "OPEN"]
        for key in dict.fromkeys([*listed, *still_open]):
            old = prs.get(key)
            if old and old["state"] != "OPEN" and old["updatedAt"] == listed[key]:
                continue
            prs[key] = snapshot(cfg, key, me, old)
            lines += difference(key, old, prs[key])
    return lines


def merged_bases(prs, key):
    """The merged PRs of the same repo whose branch this PR still has as its base."""
    return [other for other, pr in prs.items()
            if repo_of(other) == repo_of(key) and pr["head"] == prs[key]["base"] and pr["state"] == "MERGED"]


def stale_threads(pr, now):
    """The open threads of a PR that have waited too long."""
    return [thread for thread in pr["threads"]
            if now - datetime.fromisoformat(thread["at"].replace("Z", "+00:00")) > STALE_THREAD]


def blockers(prs):
    """{"repo#n kind": detail} of what holds up each open PR."""
    found, now = {}, datetime.now(timezone.utc)
    for key, pr in prs.items():
        if pr["state"] != "OPEN":
            continue
        if pr["ci"] == "red":
            found[f"{key} ci-red"] = pr["url"] + "/checks"
        if pr["review"] == "CHANGES_REQUESTED":
            found[f"{key} changes-requested"] = pr["url"]
        if pr["mergeable"] == "CONFLICTING":
            found[f"{key} conflict"] = f"base {pr['base']}"
        for other in merged_bases(prs, key):
            found[f"{key} rebase"] = f"base PR {other} merged"
        for thread in stale_threads(pr, now):
            found[f"{key} thread {thread['where']}"] = f"{thread['by']}: {thread['text']}"
    return found


def task_status(task, shared, prs):
    """todo, wip or done, from the PRs in the task's repos. None when a repo it shares with another task decides it:
    nothing tells whose PR is whose there. A PR that was closed without a merge does not count."""
    live = {repo: [pr for key, pr in prs.items() if repo_of(key) == repo and pr["state"] != "CLOSED"]
            for repo in task["repos"]}
    if not any(live.values()):
        return "todo"
    if any(pr["state"] == "OPEN" for repo in live if repo not in shared for pr in live[repo]):
        return "wip"
    if any(live[repo] for repo in live if repo in shared):
        return None
    return "done" if all(live.values()) else "wip"


def nudges(cfg, repos, prs, statuses):
    """{"where kind": what} of the steps that are due, for the user."""
    found = {}
    for repo in repos:
        heads = {pr["head"] for key, pr in prs.items() if repo_of(key) == repo}
        branches = gh("api", "--paginate", f"repos/{cfg['owner']}/{repo}/branches?per_page=100", "--jq", ".[].name")
        for branch in branches.splitlines():
            if names_ticket(cfg, branch) and branch not in heads:
                found[f"{repo}:{branch} no-pr"] = "the branch is pushed and has no PR: open a draft PR"
    for key, pr in prs.items():
        if kind(pr) == "draft" and pr["ci"] == "green" and not pr["threads"]:
            found[f"{key} ready"] = "CI is green and the PR is a draft: check it, then mark it ready"
    for tid, status in statuses.items():
        if status is None:
            found[f"task-{tid} status-by-hand"] = "it shares a repo with another task: set its status on the page"
    return found


def check(cfg, state):
    """Reads GitHub and compares it with the last run. Returns the new state and the lines to print."""
    repos = Counter(repo for task in cfg["tasks"].values() for repo in task["repos"])
    shared = {repo for repo, tasks in repos.items() if tasks > 1}
    me = state.get("me") or gh("api", "user", "--jq", ".login").strip()
    prs = dict(state.get("prs", {}))
    lines = read_prs(cfg, repos, prs, me)

    statuses = {tid: task_status(task, shared, prs) for tid, task in cfg["tasks"].items()}
    blocked, due = blockers(prs), nudges(cfg, repos, prs, statuses)
    was_blocked, was_due, written = (state.get(name, {}) for name in ("blockers", "nudges", "status"))
    lines += [f"BLOCKER {item} {detail}" for item, detail in blocked.items() if item not in was_blocked]
    lines += [f"SOLVED {item}" for item in was_blocked if item not in blocked]
    lines += [f"NUDGE {item} {what}" for item, what in due.items() if item not in was_due]
    moved = {tid: status for tid, status in statuses.items() if status not in (None, written.get(tid))}
    lines += [f"STATUS task-{tid} {written.get(tid, '-')} -> {status}" for tid, status in moved.items()]
    return {**state, "me": me, "prs": prs, "blockers": blocked, "nudges": due,
            "status": {tid: status or written.get(tid, "-") for tid, status in statuses.items()},
            "lastRun": datetime.now().strftime("%a %H:%M")}, lines


def summary(cfg, state):
    """The full status, grouped by task: each PR with its state, CI and threads, then its blockers and nudges."""
    items = [("BLOCKER", item) for item in state["blockers"]] + [("NUDGE", item) for item in state["nudges"]]
    lines = ["", "Status:"]
    for tid, task in cfg["tasks"].items():
        lines.append(f"Task {tid} {task['name']} ({state['status'].get(tid, '-')})")
        for key, pr in sorted(state["prs"].items()):
            if repo_of(key) not in task["repos"] or pr["state"] == "CLOSED":
                continue
            review = f", {pr['review'].lower().replace('_', ' ')}" if pr["review"] and pr["state"] == "OPEN" else ""
            threads = f", {len(pr['threads'])} open threads" if pr["threads"] else ""
            lines.append(f"  {key} {kind(pr)}, CI {pr['ci']}{review}{threads}")
            lines += [f"    {word} {item[len(key) + 1:]}" for word, item in items if item.startswith(key + " ")]
        own = (f"task-{tid} ", *(f"{repo}:" for repo in task["repos"]))
        lines += [f"  NUDGE {item}" for item in state["nudges"] if item.startswith(own)]
    return "\n".join(lines)


def save(file, state):
    file.write_text(json.dumps(state, indent=1) + "\n")


def main(argv):
    epic = argv[0] if argv and not argv[0].startswith("-") else sys.exit(__doc__)
    cfg, file = config(epic), EPICS / epic / "state.json"
    old = json.loads(file.read_text()) if file.exists() else {}
    today, cron = datetime.now().date().isoformat(), "--cron" in argv
    if "--usage-done" in argv:
        save(file, {**old, "usageDay": today})
        return
    if cron and old and not in_hours(cfg):  # the first run goes at any time
        print("Outside working hours.")
        return
    state, lines = check(cfg, old)
    # A session that could not write the usage must not start again on each quiet tick.
    if state.get("usageDay") != today and (lines or not cron or state.get("usageAsked") != today):
        lines.append("USAGE due")
        state["usageAsked"] = today
    save(file, state)
    print("\n".join(lines) or f"No change since {old.get('lastRun')}.")
    if "--summary" in argv:
        print(summary(cfg, state))


if __name__ == "__main__":
    main(sys.argv[1:])
