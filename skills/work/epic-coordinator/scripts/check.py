#!/usr/bin/env python3
"""The coordinator's check of one epic. It reads the epic's PRs from GitHub, compares them with the last run,
applies the blocker rules, and writes the new state. It prints only what changed, so a quiet run costs one line.

Usage: check.py <epic> [--cron] [--summary] [--full]
  --cron     the scheduled run: stop outside the working hours. A run without it runs at any time.
  --summary  after the changes, print the full status of every task and PR
  --full     take a fresh snapshot of every PR, not only the changed ones
  --usage-done  record that the epic page got today's usage, then stop

Files, in $EPICS_DIR/<epic>/ (default ~/dev/docs/epics):
  epic.json   the config that people edit: tickets, tasks and their repos, hours, estimate
  state.json  this script's memory: the PR snapshots, the open blockers, the task statuses, the last run

Output lines:
  No change since <time>.          nothing new; the caller stops
  Outside working hours.           only with --cron; the caller stops
  NEW repo#n <title>               a PR that the last run did not know
  CHANGE repo#n <what>             a PR whose state, draft flag, CI or review changed
  BLOCKER repo#n <kind> <detail>   a blocker that the last run did not report
  SOLVED repo#n <kind>             a blocker of the last run that is gone
  NUDGE repo#n <what>              a step that is due, for the user
  STATUS task-N <old> -> <new>     a task status to write to the epic page
  USAGE due                        the daily usage update of the epic page is due
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

STALE_THREAD = timedelta(hours=2)  # an open review thread with the reviewer's word last for this long needs the user
QUERY = """query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){
state isDraft reviewDecision mergeable updatedAt baseRefName headRefName title url
commits(last:1){nodes{commit{statusCheckRollup{state}}}}
reviewThreads(first:100){nodes{isResolved path line comments(last:1){nodes{author{login} createdAt bodyText}}}}}}}"""
CI = {"SUCCESS": "green", "FAILURE": "red", "ERROR": "red", "PENDING": "pending", "EXPECTED": "pending"}


def gh(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode:
        raise SystemExit(f"gh {' '.join(args[:3])} failed: {out.stderr.strip()}")
    return json.loads(out.stdout or "null")


def now():
    return datetime.now(timezone.utc)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def in_hours(cfg):
    local = datetime.now()
    start, end = cfg.get("hours", [10, 16])
    return local.weekday() < 5 and start <= local.hour < end


def listing(cfg, repo):
    """{number: {number, title, updatedAt, state}} of the repo's PRs whose title or branch carries a ticket key."""
    rows = gh("pr", "list", "-R", f"{cfg['owner']}/{repo}", "--state", "all", "--limit", "100",
              "--json", "number,title,headRefName,updatedAt,state")
    keys = [k.upper() for k in cfg["tickets"]]
    return {str(r["number"]): r for r in rows
            if any(k in (r["title"] + " " + r["headRefName"]).upper() for k in keys)}


def snapshot(cfg, repo, number, me):
    pr = gh("api", "graphql", "-f", f"query={QUERY}", "-F", f"o={cfg['owner']}", "-F", f"r={repo}",
            "-F", f"n={number}")["data"]["repository"]["pullRequest"]
    roll = (pr["commits"]["nodes"] or [{}])[0].get("commit", {}).get("statusCheckRollup") or {}
    threads = []
    for t in pr["reviewThreads"]["nodes"]:
        last = (t["comments"]["nodes"] or [None])[0]
        if t["isResolved"] or not last or (last["author"] or {}).get("login") == me:
            continue
        threads.append({"where": f"{t['path']}:{t['line']}", "by": (last["author"] or {}).get("login", "?"),
                        "at": last["createdAt"], "text": " ".join(last["bodyText"].split())[:120]})
    return {"title": pr["title"], "url": pr["url"], "state": pr["state"], "draft": pr["isDraft"],
            "review": pr["reviewDecision"] or "", "mergeable": pr["mergeable"], "ci": CI.get(roll.get("state"), "none"),
            "base": pr["baseRefName"], "head": pr["headRefName"], "updatedAt": pr["updatedAt"], "threads": threads}


def blockers(key, pr, prs):
    """{kind: detail} of one open PR."""
    if pr["state"] != "OPEN":
        return {}
    found = {}
    if pr["ci"] == "red":
        found["ci-red"] = pr["url"] + "/checks"
    if pr["review"] == "CHANGES_REQUESTED":
        found["changes-requested"] = pr["url"]
    if pr["mergeable"] == "CONFLICTING":
        found["conflict"] = f"base {pr['base']}"
    repo = key.split("#")[0]
    for other_key, other in prs.items():
        if other_key.startswith(repo + "#") and other["head"] == pr["base"] and other["state"] == "MERGED":
            found["rebase"] = f"base PR {other_key} merged"
    for t in pr["threads"]:
        if now() - stamp(t["at"]) > STALE_THREAD:
            found[f"thread {t['where']}"] = f"{t['by']}: {t['text']}"
    return found


def nudges(pr):
    if pr["state"] == "OPEN" and pr["draft"] and pr["ci"] == "green" and not pr["threads"]:
        return {"ready": "CI is green and the PR is a draft: run /pr-open, then mark it ready"}
    return {}


def task_status(cfg, prs):
    status = {}
    for tid, task in cfg["tasks"].items():
        mine = [p for k, p in prs.items() if k.split("#")[0] in task["repos"] and p["state"] != "CLOSED"]
        if not mine:
            status[tid] = "todo"
        elif all(p["state"] == "MERGED" for p in mine) and all(
                any(k.startswith(r + "#") for k in prs) for r in task["repos"]):
            status[tid] = "done"
        else:
            status[tid] = "wip"
    return status


def summary(cfg, state):
    """The full status, grouped by task: each PR with its state, CI and threads, then its blockers and nudges."""
    prs, lines = state.get("prs", {}), ["", "Status:"]
    for tid, task in cfg["tasks"].items():
        lines.append(f"Task {tid} {task['name']} ({state.get('status', {}).get(tid, '-')})")
        for key, pr in sorted(prs.items()):
            if key.split("#")[0] not in task["repos"] or pr["state"] == "CLOSED":
                continue
            kind = "draft" if pr["state"] == "OPEN" and pr["draft"] else pr["state"].lower()
            extra = f", {len(pr['threads'])} open threads" if pr["threads"] else ""
            review = f", {pr['review'].lower().replace('_', ' ')}" if pr["review"] and pr["state"] == "OPEN" else ""
            lines.append(f"  {key} {kind}, CI {pr['ci']}{review}{extra}")
            for k in list(state.get("blockers", {})) + list(state.get("nudges", {})):
                if k.startswith(key + " "):
                    lines.append(f"    {'BLOCKER' if k in state.get('blockers', {}) else 'NUDGE'} {k[len(key) + 1:]}")
        for k in state.get("nudges", {}):
            if k.split(":")[0] in task["repos"] and k.endswith(" no-pr"):
                lines.append(f"  NUDGE {k}")
    return "\n".join(lines)


def main(argv):
    epic = argv[0] if argv and not argv[0].startswith("-") else sys.exit(__doc__)
    cron, full = "--cron" in argv, "--full" in argv
    folder = Path(os.environ.get("EPICS_DIR", Path.home() / "dev" / "docs" / "epics")) / epic
    cfg = json.loads((folder / "epic.json").read_text())
    state_file = folder / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    first = not state
    if "--usage-done" in argv:
        state["usageDay"] = datetime.now().date().isoformat()
        state_file.write_text(json.dumps(state, indent=1) + "\n")
        return
    if cron and not (first or in_hours(cfg)):
        print("Outside working hours.")
        return
    me = state.get("me") or gh("api", "user")["login"]
    prs, out = state.get("prs", {}), []

    for task in cfg["tasks"].values():
        for repo in task["repos"]:
            for number, row in listing(cfg, repo).items():
                key = f"{repo}#{number}"
                old = prs.get(key)
                if not (full or first or old is None or old["updatedAt"] != row["updatedAt"]
                        or (old["state"] == "OPEN" and (old["ci"] == "pending" or old["threads"]))):
                    continue
                new = snapshot(cfg, repo, number, me)
                if old is None:
                    out.append(f"NEW {key} {new['title']} ({'draft' if new['state'] == 'OPEN' and new['draft'] else new['state'].lower()})")
                else:
                    diff = [f"{f} {old[f]} -> {new[f]}" for f in ("state", "draft", "ci", "review", "base")
                            if old.get(f) != new[f]]
                    if diff:
                        out.append(f"CHANGE {key} " + ", ".join(diff))
                prs[key] = new

    old_blockers, open_blockers, open_nudges = state.get("blockers", {}), {}, {}
    keys = [k.upper() for k in cfg["tickets"]]
    for task in cfg["tasks"].values():
        for repo in task["repos"]:
            heads = {p["head"] for k, p in prs.items() if k.startswith(repo + "#")}
            branches = gh("api", f"repos/{cfg['owner']}/{repo}/branches?per_page=100", "--jq", "[.[].name]")
            for b in branches:
                if any(k in b.upper() for k in keys) and b not in heads:
                    open_nudges[f"{repo}:{b} no-pr"] = "the branch is pushed and has no PR: run /pr-draft"
    for key, pr in prs.items():
        for kind, detail in blockers(key, pr, prs).items():
            open_blockers[f"{key} {kind}"] = detail
        for kind, detail in nudges(pr).items():
            open_nudges[f"{key} {kind}"] = detail
    out += [f"BLOCKER {k} {v}" for k, v in open_blockers.items() if k not in old_blockers]
    out += [f"SOLVED {k}" for k in old_blockers if k not in open_blockers]
    out += [f"NUDGE {k} {v}" for k, v in open_nudges.items() if k not in state.get("nudges", {})]

    old_status, status = state.get("status", {}), task_status(cfg, prs)
    out += [f"STATUS task-{t} {old_status.get(t, '-')} -> {s}" for t, s in status.items() if old_status.get(t) != s]

    today = datetime.now().date().isoformat()
    if state.get("usageDay") != today:
        out.append("USAGE due")

    state.update(me=me, prs=prs, blockers=open_blockers, nudges=open_nudges, status=status,
                 lastRun=datetime.now().strftime("%a %H:%M"))
    state_file.write_text(json.dumps(state, indent=1) + "\n")
    print("\n".join(out) if out else f"No change since {state.get('prevRun', state['lastRun'])}.")
    if "--summary" in argv:
        print(summary(cfg, state))
    state["prevRun"] = state["lastRun"]
    state_file.write_text(json.dumps(state, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
