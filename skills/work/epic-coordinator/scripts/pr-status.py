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
import urllib.parse
import urllib.request
from pathlib import Path

from epic import GhFailed, brief, gh, pull_request

TAIL = 8  # log lines for each failed step
FINDINGS = 15  # lines of the Sonar part
NAME = re.compile(r"[\w.][\w.-]*")  # an owner or a repo: never an option of gh
ERRORS = re.compile(r"error|fail|exception|exited|not match|denied", re.I)
ACTIONS_JOB = re.compile(r"/actions/runs/\d+/job/(\d+)")
CIRCLECI_JOB = re.compile(r"/workflow/([0-9a-f-]+)/job/([0-9a-f-]+)")
SONAR = Path.home() / ".claude" / "skills" / "sonar" / "scripts" / "sonar.sh"
FIELDS = """commits(last:1){nodes{commit{statusCheckRollup{state}}}}
reviewThreads(first:100){nodes{isResolved path line
first:comments(first:1){totalCount nodes{bodyText}} last:comments(last:1){nodes{author{login} bodyText}}}}"""


def tail(text):
    """The last error lines of a log, or its last lines when none looks like an error."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    return ([line for line in lines if ERRORS.search(line)] or lines)[-TAIL:]


def circleci(url):
    """The JSON at a URL. The token goes only to CircleCI: a step's output_url can be on another host."""
    own = url.startswith("https://circleci.com/")
    request = urllib.request.Request(url, headers={"Circle-Token": os.environ["CIRCLECI_TOKEN"]} if own else {})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return json.load(answer)


def circleci_log(workflow, job):
    """The end of each failed step. Only the old API (v1.1) has the steps, and it knows a job by its number."""
    jobs = circleci(f"https://circleci.com/api/v2/workflow/{workflow}/job")["items"]
    found = next(item for item in jobs if item["id"] == job)
    slug, number = urllib.parse.quote(found["project_slug"].replace("github", "gh")), int(found["job_number"])
    lines = []
    for step in circleci(f"https://circleci.com/api/v1.1/project/{slug}/{number}")["steps"]:
        for action in step["actions"]:
            if action.get("failed") and action.get("output_url"):
                output = "".join(part.get("message", "") for part in circleci(action["output_url"]))
                lines += [f"step: {step['name']}", *tail(output)]
    return lines


def log(link, repo):
    """The end of a failed job's log, or no lines when the link is not one of a job whose log can be read."""
    actions, circle = ACTIONS_JOB.search(link), CIRCLECI_JOB.search(link)
    try:
        if actions:
            return tail(gh("run", "view", "--job", actions[1], "-R", repo, "--log-failed"))
        if circle and os.environ.get("CIRCLECI_TOKEN"):
            return circleci_log(*circle.groups())
    except (Exception, GhFailed) as problem:  # a log is a help, not a must: the link is there too
        return [f"(no log: {problem!r})"]
    return []


def ci(pr, repo, number):
    """How many checks failed and still run, then each failed one with the end of its log."""
    checks = []
    if any(node["commit"]["statusCheckRollup"] for node in pr["commits"]["nodes"]):  # gh fails on a PR without checks
        checks = json.loads(gh("pr", "checks", number, "-R", repo, "--json", "name,state,bucket,link"))
    failed = [check for check in checks if check["bucket"] in ("fail", "cancel")]
    pending = sum(check["bucket"] == "pending" for check in checks)
    lines = [f"CI: {len(failed)} failed, {pending} pending, {len(checks) - len(failed) - pending} other"]
    for check in failed:
        lines.append(f"  {check['state']} {check['name']}  {check['link']}")
        lines += [f"    {line}" for line in log(check["link"], repo)]
    return lines


def threads(pr):
    """The open review threads, each with its first and its last comment."""
    still_open = [t for t in pr["reviewThreads"]["nodes"] if not t["isResolved"] and t["last"]["nodes"]]
    lines = [f"Open review threads: {len(still_open)}"]
    for thread in still_open:
        count, first, last = thread["first"]["totalCount"], thread["first"]["nodes"][0], thread["last"]["nodes"][0]
        by = (last["author"] or {}).get("login", "?")
        lines.append(f"  {thread['path']}:{thread['line']}  {count} comments, last by {by}")
        lines.append(f"    first: {brief(first['bodyText'], 200)}")
        if count > 1:
            lines.append(f"    last:  {brief(last['bodyText'], 200)}")
    return lines


def sonar(repo, number):
    """What the sonar skill finds on the PR, or no lines without the skill or the repo's folder."""
    folder = Path.home() / "dev" / repo
    if not (folder.is_dir() and SONAR.exists()):
        return []
    out = subprocess.run(["bash", str(SONAR), number], capture_output=True, text=True, cwd=folder)
    lines = (out.stdout or out.stderr).strip().splitlines()
    more = [f"  ... {len(lines) - FINDINGS} more: run sonar.sh {number} in {folder}"] if len(lines) > FINDINGS else []
    return ["Sonar:", *(f"  {line}" for line in lines[:FINDINGS]), *more]


def main(argv):
    if len(argv) != 4 or argv[2] != "--owner" or not argv[1].isdecimal():
        sys.exit(__doc__)
    repo, number, owner = argv[0], str(int(argv[1])), argv[3]
    if not NAME.fullmatch(repo) or not NAME.fullmatch(owner):
        sys.exit(__doc__)
    pr = pull_request(owner, repo, number, FIELDS)
    print("\n".join([f"{owner}/{repo}#{number}", *ci(pr, f"{owner}/{repo}", number), *threads(pr),
                     *sonar(repo, number)]))


if __name__ == "__main__":
    main(sys.argv[1:])
