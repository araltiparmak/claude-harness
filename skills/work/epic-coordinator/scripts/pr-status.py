#!/usr/bin/env python3
"""A short summary of what is still open on one PR: the failed checks, the open review threads, and the Sonar
findings. Use it instead of reading the PR page, the CI logs and the threads one by one.

Usage: pr-status.py <repo> <number> --owner <owner>

The owner is the GitHub user or org of the repo, as `owner` in epic.json.

A failed GitHub Actions job prints the last lines of its failed steps. A failed CircleCI job prints the same when
CIRCLECI_TOKEN is set in the environment, else its link. The Sonar part runs the sonar skill's script from
~/dev/<repo> when that folder exists.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

TAIL = 8  # log lines for each failed step, after the error lines
ERRORS = re.compile(r"error|fail|exception|exited|not match|denied", re.I)
THREADS = """query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){
reviewThreads(first:100){nodes{isResolved path line comments(first:20){nodes{author{login} bodyText}}}}}}}"""
SONAR = Path.home() / ".claude" / "skills" / "sonar" / "scripts" / "sonar.sh"
BAD = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED"}


def run(cmd, cwd=None):
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return out.stdout if out.returncode == 0 else ""


def short(lines):
    """The error lines of a log, else its last TAIL lines, with no empty lines."""
    lines = [l.rstrip() for l in lines if l.strip()]
    errors = [l for l in lines if ERRORS.search(l)]
    return (errors or lines)[-TAIL:]


def circleci_tail(link):
    token = os.environ.get("CIRCLECI_TOKEN")
    m = re.search(r"/workflow/([0-9a-f-]+)/job/([0-9a-f-]+)", link)
    if not (token and m):
        return []

    def get(url):
        req = urllib.request.Request(url, headers={"Circle-Token": token})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    try:
        job = next(j for j in get(f"https://circleci.com/api/v2/workflow/{m[1]}/job")["items"] if j["id"] == m[2])
        detail = get(f"https://circleci.com/api/v1.1/project/{job['project_slug'].replace('github', 'gh')}"
                     f"/{job['job_number']}")
        lines = []
        for step in detail["steps"]:
            for action in step["actions"]:
                if action.get("failed") and action.get("output_url"):
                    text = "".join(o.get("message", "") for o in get(action["output_url"]))
                    lines += [f"    step: {step['name']}"] + ["    " + l for l in short(text.splitlines())]
        return lines
    except Exception as e:  # a log is a help, not a must: show the link instead
        return [f"    (no log: {e.__class__.__name__})"]


def main(argv):
    if len(argv) < 2 or "--owner" not in argv:
        sys.exit(__doc__)
    repo, number = argv[0], argv[1]
    owner = argv[argv.index("--owner") + 1]
    full = f"{owner}/{repo}"

    print(f"{full}#{number}")
    checks = json.loads(run(["gh", "pr", "checks", number, "-R", full, "--json", "name,state,link"]) or "[]")
    failed = [c for c in checks if c["state"] in BAD and "/job/" in c["link"] or c["state"] in BAD and "/actions/" in c["link"]]
    pending = [c for c in checks if c["state"] in ("PENDING", "QUEUED", "IN_PROGRESS")]
    print(f"CI: {len(failed)} failed, {len(pending)} pending, {len(checks) - len(failed) - len(pending)} other")
    for c in failed:
        print(f"  FAILED {c['name']}  {c['link']}")
        m = re.search(r"/actions/runs/(\d+)", c["link"])
        if m:
            log = run(["gh", "run", "view", m[1], "-R", full, "--log-failed"]).splitlines()
            print("\n".join("    " + l for l in short(log)))
        elif "circleci.com" in c["link"]:
            print("\n".join(circleci_tail(c["link"])))

    data = json.loads(run(["gh", "api", "graphql", "-f", f"query={THREADS}", "-F", f"o={owner}", "-F", f"r={repo}",
                           "-F", f"n={number}"]) or "{}")
    nodes = (((data.get("data") or {}).get("repository") or {}).get("pullRequest") or {}).get("reviewThreads", {})
    open_threads = [t for t in nodes.get("nodes", []) if not t["isResolved"]]
    print(f"Open review threads: {len(open_threads)}")
    for t in open_threads:
        comments = t["comments"]["nodes"]
        first, last = comments[0], comments[-1]
        print(f"  {t['path']}:{t['line']}  {len(comments)} comments, last by {(last['author'] or {}).get('login')}")
        print(f"    first: {' '.join(first['bodyText'].split())[:200]}")
        if len(comments) > 1:
            print(f"    last:  {' '.join(last['bodyText'].split())[:200]}")

    folder = Path.home() / "dev" / repo
    if folder.is_dir() and SONAR.exists():
        out = subprocess.run(["bash", str(SONAR), number], capture_output=True, text=True, cwd=folder)
        lines = (out.stdout or out.stderr).strip().splitlines()
        print("Sonar:")
        print("\n".join("  " + l for l in lines[:15]))
        if len(lines) > 15:
            print(f"  ... {len(lines) - 15} more: run sonar.sh {number} in {folder}")


if __name__ == "__main__":
    main(sys.argv[1:])
