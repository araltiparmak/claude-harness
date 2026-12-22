#!/usr/bin/env python3
"""The CircleCI jobs of your open pull requests: their status, and approval of dev and test deploys.

Usage:
  ci-jobs.py                   list every job of each PR's latest pipeline; in a terminal, then
                               ask which approval to give
  ci-jobs.py approve <id> ...  approve the waiting jobs with these ids, as the list shows them ('all' for every one)
  ci-jobs.py serve [port]      dashboard at http://localhost:8765 (ci-jobs.html), refreshed every 30 s

Config: ci-jobs.json next to this script (git ignores it), or the file that CI_JOBS_CONFIG names. Copy
ci-jobs.example.json to ci-jobs.json and fill it in. It holds the approval job names and, optionally, the Jira site
and key prefixes that link ticket keys in PR titles and branch names.

Env: CIRCLECI_TOKEN, a CircleCI personal API token. Needs gh, signed in.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CONFIG = Path(os.environ.get("CI_JOBS_CONFIG", Path(__file__).with_name("ci-jobs.json")))
API = "https://circleci.com/api/v2"
PRS_QUERY = """{ search(query: "is:pr is:open author:@me archived:false", type: ISSUE, first: 100) {
  nodes { ... on PullRequest { number title url headRefName repository { nameWithOwner } } } } }"""


@functools.cache
def config():
    """The names of the approval jobs that may be approved from here, and the Jira site and key prefixes."""
    if not CONFIG.is_file():
        sys.exit(f"no config at {CONFIG}; copy {Path(__file__).with_name('ci-jobs.example.json')} there and fill it in")
    try:
        cfg = json.loads(CONFIG.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"{CONFIG} is not valid JSON: {e}")
    jobs, jira = cfg.get("approval_jobs"), cfg.get("jira") or {}
    if not isinstance(jobs, list) or not all(isinstance(j, str) for j in jobs):
        sys.exit(f"{CONFIG}: approval_jobs must be a list of job names")
    return {"approval_jobs": jobs, "jira": {"url": str(jira.get("url", "")).rstrip("/"),
                                            "prefixes": [str(p) for p in jira.get("prefixes", []) if str(p).strip()]}}


def circleci(path, method="GET"):
    req = urllib.request.Request(f"{API}/{path}", method=method)
    req.add_header("Circle-Token", os.environ["CIRCLECI_TOKEN"])
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def approvable(job):
    return job["type"] == "approval" and job["status"] == "on_hold" and job["name"] in config()["approval_jobs"]


def workflows(repo, branch):
    """The workflows of a branch's latest pipeline with their jobs; none when the branch has no pipeline."""
    pipelines = circleci(f"project/gh/{repo}/pipeline?branch={urllib.parse.quote(branch, safe='')}")["items"]
    if not pipelines:
        return []
    pipeline = pipelines[0]
    return [{
        "id": wf["id"], "name": wf["name"], "status": wf["status"],
        "url": f"https://app.circleci.com/pipelines/gh/{repo}/{pipeline['number']}/workflows/{wf['id']}",
        "jobs": [{"id": job["id"], "name": job["name"], "status": job["status"], "approvable": approvable(job)}
                 for job in circleci(f"workflow/{wf['id']}/job")["items"]],
    } for wf in circleci(f"pipeline/{pipeline['id']}/workflow")["items"]]


def with_jobs(pr):
    """The PR with its workflows, or with the reason why they are missing: the other PRs still load."""
    repo, found, error = pr["repository"]["nameWithOwner"], [], None
    try:
        found = workflows(repo, pr["headRefName"])
    except urllib.error.HTTPError as e:
        error = "not a CircleCI project (gh/ slug)" if e.code == 404 else f"CircleCI HTTP {e.code}"
    except OSError as e:  # timeout, DNS, refused connection
        error = f"CircleCI not reachable: {getattr(e, 'reason', e)}"
    return {"repo": repo, "number": pr["number"], "title": pr["title"], "url": pr["url"],
            "branch": pr["headRefName"], "workflows": found, "error": error}


def snapshot():
    """Every open PR of yours with its jobs, in a fixed order."""
    gh = subprocess.run(["gh", "api", "graphql", "-f", f"query={PRS_QUERY}"], capture_output=True, text=True)
    if gh.returncode:
        raise OSError(f"gh failed: {gh.stderr.strip()}")
    prs = sorted(json.loads(gh.stdout)["data"]["search"]["nodes"],
                 key=lambda p: (p["repository"]["nameWithOwner"], p["number"]))
    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(with_jobs, prs))


def approve(workflow, job_id):
    """Approves one job, after a check that it still waits in that workflow and that the config names it."""
    if not re.fullmatch(r"[\w-]+", workflow):  # it goes into the API path
        raise ValueError("not a workflow id")
    jobs = circleci(f"workflow/{workflow}/job")["items"]
    found = next((job["id"] for job in jobs if job["id"] == job_id and approvable(job)), None)
    if not found:
        raise ValueError("it no longer waits, or approval_jobs in the config does not name it")
    circleci(f"workflow/{workflow}/approve/{found}", method="POST")


def waiting(prs):
    """(pr, workflow, job) of each approval that may be given now, in the order of the list."""
    return [(pr, wf, job) for pr in prs for wf in pr["workflows"] for job in wf["jobs"] if job["approvable"]]


def show(prs):
    """Prints the jobs of each PR. A waiting approval has its number in front and its id at the end."""
    numbers = {job["id"]: n for n, (_, _, job) in enumerate(waiting(prs), 1)}
    for pr in prs:
        print(f"{pr['repo']}#{pr['number']}  {pr['title'][:70]}")
        if not pr["workflows"]:
            print(f"      {pr['error'] or 'no pipeline for this branch'}")
        for wf in pr["workflows"]:
            print(f"      {wf['name']}  [{wf['status']}]")
            for job in wf["jobs"]:
                short_id = f"  {job['id'][:8]}" if job["approvable"] else ""
                print(f"   {numbers.get(job['id'], ''):>2}   {job['name']:<32} {job['status']}{short_id}")
        print()


def pick(words, choices):
    """The approvals that the words name: keys of `choices`, split by spaces or commas, or `all`."""
    words = " ".join(words).replace(",", " ").split()
    if words == ["all"]:
        return list(choices.values())
    unknown = [word for word in words if word not in choices]
    if unknown or not words:
        sys.exit(f"no approval '{' '.join(unknown)}'; waiting now: {', '.join(choices) or 'none'}")
    return [approval for key, approval in choices.items() if key in words]


def give(approvals):
    for pr, wf, job in approvals:
        name = f"{pr['repo']}#{pr['number']} {job['name']}"
        try:
            approve(wf["id"], job["id"])
        except (ValueError, OSError) as e:
            sys.exit(f"stopped at {name}: {e}")
        print(f"approved {name}")


class Dashboard(BaseHTTPRequestHandler):
    def local(self):
        # Only this machine's browser tab: refuse other hosts (DNS rebinding) and other sites' pages.
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        return host.split(":")[0] in ("localhost", "127.0.0.1") and (origin is None or urllib.parse.urlsplit(origin).netloc == host)

    def start(self, code, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def reply(self, code, body):
        self.start(code, "application/json")
        self.wfile.write(json.dumps(body).encode())

    def page(self):
        self.start(200, "text/html; charset=utf-8")
        with Path(__file__).with_name("ci-jobs.html").open("rb") as file:
            shutil.copyfileobj(file, self.wfile)

    def do_GET(self):
        if not self.local():
            return self.reply(403, {"error": "forbidden"})
        if self.path == "/":
            return self.page()
        if self.path == "/api/prs":
            try:
                return self.reply(200, {"prs": snapshot(), "jira": config()["jira"]})
            except Exception as e:  # noqa: BLE001 - shown on the page
                return self.reply(502, {"error": str(e)})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        sent = self.rfile.read(int(self.headers.get("Content-Length", 0)))  # first: unread data can lose the reply
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {"error": "forbidden"})
        if self.path != "/api/approve":
            return self.reply(404, {"error": "not found"})
        try:
            body = json.loads(sent or b"{}")
            approve(body["workflow"], body["job"])
            self.reply(200, {})
        except (KeyError, TypeError, ValueError, OSError) as e:  # a bad body, or CircleCI refused or unreachable
            self.reply(400, {"error": str(e)})

    def log_message(self, *args):
        """Prints nothing: the page asks every 30 seconds."""


def serve(port):
    url = f"http://localhost:{port}"
    server = ThreadingHTTPServer(("127.0.0.1", port), Dashboard)
    print(f"dashboard at {url} (Ctrl-C to stop)")
    subprocess.run(["open", "-a", "Google Chrome", url], check=False)
    server.serve_forever()


def main(args):
    if args[:1] not in ([], ["approve"], ["serve"]):
        sys.exit(__doc__)
    config()  # a missing or a wrong config stops here
    if "CIRCLECI_TOKEN" not in os.environ:
        sys.exit("CIRCLECI_TOKEN is not set; create one at https://app.circleci.com/settings/user/tokens")
    if args[:1] == ["serve"]:
        serve(int(args[1]) if len(args) > 1 else 8765)
        return
    try:
        prs = snapshot()
    except OSError as e:
        sys.exit(str(e))
    approvals = waiting(prs)
    if args:
        give(pick(args[1:], {approval[2]["id"][:8]: approval for approval in approvals}))
        return
    show(prs)
    if not prs:
        print("no open pull requests")
    elif approvals and sys.stdin.isatty():
        answer = input("approve (numbers, 'all', or Enter to skip): ").split()
        if answer:
            give(pick(answer, {str(n): approval for n, approval in enumerate(approvals, 1)}))


if __name__ == "__main__":
    main(sys.argv[1:])
