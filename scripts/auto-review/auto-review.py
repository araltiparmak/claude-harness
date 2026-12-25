#!/usr/bin/env python3
"""Reviews the open pull requests that wait for you as a code owner, and posts the review from your account.

Usage:
  auto-review.py                         review every waiting pull request and post the reviews
  auto-review.py --dry-run [<pr-url>]    print the reviews, post nothing; with a URL, review that pull request
  auto-review.py start | stop | status   the launchd job that runs it on weekdays (macOS)

The review comes from your own pr-review skill. Needs gh (signed in), git, claude and that skill.
Read README.md in this folder before the first real run.
"""
import datetime
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = "sonnet"  # or "opus"; the review text names it
MAX_AGE_DAYS = 7  # older pull requests are left alone
MAX_DIFF_CHARS = 300_000  # a larger diff is left to you
TIMES = [divmod(m, 60) for m in range(9 * 60 + 30, 16 * 60 + 1, 15)]  # 09:30 to 16:00 local time, Monday to Friday
MAX_TRIES = 3  # failed reviews of one commit, before it is left to you
TOO_LARGE = "too large, review it yourself"
LABEL = "com.user.auto-review"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
LOG = Path.home() / "Library/Logs/auto-review.log"
TRIES = Path.home() / ".cache/auto-review/tries.json"  # {"<url>@<commit>": failed reviews}
SKILL = "pr-review"  # your own review skill, in ~/.claude/skills
TOOLS = "Read,Grep,Glob,Bash"  # the only tools; outside the checkout and the skill's folder, reading needs a rule
ALLOWED = ["gh pr view {url}", "gh pr diff {url}", "gh pr checks {url}"]  # Bash commands, for this pull request only
DENIED = ["gh pr review", "gh pr comment", "gh pr merge", "gh api"]  # also when your own settings allow them
HANDOVER = ("This is an unattended run. Do not post the review or ask questions: return the finished review as the "
            "structured output, and a script posts it. Write it for the author of the pull request, without a word "
            "about this run, posting or permissions. The working directory holds the head commit. The gh commands you "
            "may run start with: ")

FIELDS = """number url headRefOid state repository { nameWithOwner }
  reviewRequests(first: 50) { nodes { asCodeOwner requestedReviewer {
    ... on User { login }
    ... on Team { members(query: $me, first: 20) { nodes { login } } } } } }
  reviews(author: $me, last: 50) { nodes { commit { oid } } }"""
SEARCH = "query($q: String!, $me: String!) { search(query: $q, type: ISSUE, first: 50) { nodes { ... on PullRequest { %s } } } }" % FIELDS
ONE = "query($url: URI!, $me: String!) { resource(url: $url) { ... on PullRequest { %s } } }" % FIELDS
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["summary", "approve", "findings"],
    "properties": {
        "summary": {"type": "string", "description": "the verdict in one to three sentences"},
        "approve": {"type": "boolean", "description": "false when a finding is blocking or you are unsure"},
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["path", "line", "blocking", "comment"],
            "properties": {"path": {"type": "string"},
                           "line": {"type": "integer", "description": "in the new version of the file"},
                           "blocking": {"type": "boolean", "description": "must be fixed before the merge"}, "comment": {"type": "string"}}}}}}


def run(*cmd, **kwargs):
    try:  # errors="replace": a diff can hold bytes that are not UTF-8
        done = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", **kwargs)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"{' '.join(cmd[:3])} took longer than {error.timeout:.0f} s") from None
    if done.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {(done.stderr or done.stdout).strip()[:500]}")
    return done.stdout


def graphql(query, **variables):
    args = [a for name, value in variables.items() for a in ("-f", f"{name}={value}")]
    return json.loads(run("gh", "api", "graphql", "-f", f"query={query}", *args))["data"]


def waits_for_me(pr, me):
    """Open, requested from me or my team because of CODEOWNERS, and its last commit has no review of mine."""
    def mine(request):
        reviewer = request["requestedReviewer"] or {}
        logins = [reviewer.get("login")] + [m["login"] for m in reviewer.get("members", {}).get("nodes", [])]
        return request["asCodeOwner"] and me in logins
    reviewed = {(r["commit"] or {}).get("oid") for r in pr["reviews"]["nodes"]}
    return (pr["state"] == "OPEN" and pr["headRefOid"] not in reviewed
            and any(mine(r) for r in pr["reviewRequests"]["nodes"]))


def waiting(me):
    since = datetime.date.today() - datetime.timedelta(days=MAX_AGE_DAYS)
    q = f"is:pr is:open draft:false archived:false review-requested:{me} created:>={since}"
    return [pr for pr in graphql(SEARCH, q=q, me=me)["search"]["nodes"] if waits_for_me(pr, me)]


def commentable(diff):
    """The (path, line) pairs of the new version that GitHub accepts an inline comment on."""
    found, path, line = set(), None, 0  # line 0: in a file's header, where "+++ " is the path and not an added line
    for text in diff.split("\n"):  # not splitlines(), which also splits at a form feed inside a line
        if text.startswith("diff --git "):
            path, line = None, 0
        elif hunk := re.match(r"@@ -\S+ \+(\d+)", text):
            line = int(hunk[1])
        elif line and text.startswith(("+", " ")):
            found.add((path, line))
            line += 1
        elif not line and text.startswith("+++ b/"):
            path = text[6:].rstrip("\t")
    return found


def checkout(pr, folder):
    """The head commit as plain files: no hooks, no symlinks, no LFS downloads."""
    git = ["git", "-C", str(folder), "-c", "core.symlinks=false", "-c", "credential.helper=",
           "-c", "credential.helper=!gh auth git-credential"]
    env = {**os.environ, "GIT_LFS_SKIP_SMUDGE": "1", "GIT_TERMINAL_PROMPT": "0"}
    run("git", "init", "-q", str(folder))
    run(*git, "fetch", "-q", "--depth", "1", f"https://github.com/{pr['repository']['nameWithOwner']}.git",
        f"refs/pull/{pr['number']}/head", env=env)
    run(*git, "checkout", "-q", pr["headRefOid"], env=env)


def ask_claude(pr, folder):
    """The review of your own skill, as SCHEMA. Claude can read the checkout and this pull request, and post nothing.
    Settings, skills and CLAUDE.md of the repo are not loaded: the author of the pull request could have changed them."""
    allowed = [command.format(url=pr["url"]) for command in ALLOWED]
    out = json.loads(run(
        "claude", "-p", f"/{SKILL} {pr['url']}", "--model", MODEL, "--append-system-prompt", HANDOVER + ", ".join(allowed),
        "--setting-sources", "user", "--strict-mcp-config", "--permission-mode", "manual", "--permission-prompts", "none",
        "--tools", TOOLS, "--add-dir", str(Path.home() / ".claude/skills" / SKILL),
        "--allowedTools", *(f"Bash({c}:*)" for c in allowed), "--disallowedTools", *(f"Bash({c}:*)" for c in DENIED),
        "--no-session-persistence",
        "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
        stdin=subprocess.DEVNULL, cwd=folder, timeout=1800))
    if out.get("is_error") or not out.get("structured_output"):
        raise RuntimeError(f"/{SKILL} gave no review: {str(out.get('result'))[:500]}")
    return out["structured_output"]


def build_review(answer, diff, sha):
    """The GitHub review. It approves only when Claude approves and no finding is blocking; it never requests changes."""
    lines, inline, rest = commentable(diff), [], []
    for f in answer["findings"]:
        comment = f["comment"] if f["blocking"] else f"Minor: {f['comment']}"
        if (f["path"], f["line"]) in lines:
            inline.append({"path": f["path"], "line": f["line"], "side": "RIGHT", "body": comment})
        else:
            rest.append(f"- `{f['path']}:{f['line']}` {comment}")
    approve = answer["approve"] and not any(f["blocking"] for f in answer["findings"])
    body = "\n\n".join(filter(None, [answer["summary"], "\n".join(rest), f"_AI review by Claude {MODEL.capitalize()}._"]))
    return {"commit_id": sha, "event": "APPROVE" if approve else "COMMENT", "body": body, "comments": inline}


def review(pr, me, dry_run):
    """Reviews one pull request and returns what happened, in a few words."""
    api = f"repos/{pr['repository']['nameWithOwner']}/pulls/{pr['number']}"
    diff = run("gh", "api", api, "-H", "Accept: application/vnd.github.diff")
    if len(diff) > MAX_DIFF_CHARS:
        return TOO_LARGE
    with tempfile.TemporaryDirectory(prefix="auto-review-") as folder:
        checkout(pr, folder)
        result = build_review(ask_claude(pr, folder), diff, pr["headRefOid"])
    if dry_run:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return f"dry run, would post {result['event']}"
    now = graphql(ONE, url=pr["url"], me=me)["resource"]
    if now["headRefOid"] != pr["headRefOid"] or not waits_for_me(now, me):
        return "changed during the review, skipped"
    run("gh", "api", f"{api}/reviews", "--input", "-", input=json.dumps(result))
    return "approved" if result["event"] == "APPROVE" else "commented, not approved"


def notify(text):
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run argv", "-e", 'display notification (item 1 of argv) with title "Auto review"',
                        "-e", "end run", text], capture_output=True)


def load_tries():
    try:
        return json.loads(TRIES.read_text())
    except (OSError, ValueError):
        return {}


def save_tries(tries):
    TRIES.parent.mkdir(parents=True, exist_ok=True)
    TRIES.write_text(json.dumps(tries))


def review_all(dry_run=False, url=None):
    me = run("gh", "api", "user", "--jq", ".login").strip()
    prs = [graphql(ONE, url=url, me=me)["resource"]] if url else waiting(me)
    if not all(prs):
        sys.exit(f"not a pull request: {url}")
    keys = {pr["url"]: f"{pr['url']}@{pr['headRefOid']}" for pr in prs}
    tries = {}
    if not dry_run:  # keep the counts of waiting commits only, and leave out those that were tried enough
        tries = {key: n for key, n in load_tries().items() if key in keys.values()}
        prs = [pr for pr in prs if tries.get(keys[pr["url"]], 0) < MAX_TRIES]
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {len(prs)} to review", flush=True)
    failed = False
    for pr in prs:
        name = f"{pr['repository']['nameWithOwner']}#{pr['number']}"
        try:
            outcome = review(pr, me, dry_run)
            if outcome == TOO_LARGE:
                tries[keys[pr["url"]]] = MAX_TRIES
        except (RuntimeError, OSError, ValueError) as error:
            outcome, failed = f"failed: {str(error)[:300]}", True
            tries[keys[pr["url"]]] = tries.get(keys[pr["url"]], 0) + 1
        print(f"  {name}: {outcome}", flush=True)
        if not dry_run:
            save_tries(tries)
            notify(f"{name}: {outcome}")
    return int(failed)


def schedule(command):
    domain = f"gui/{os.getuid()}"
    loaded = subprocess.run(["launchctl", "print", f"{domain}/{LABEL}"], capture_output=True).returncode == 0
    if command == "status":
        print(f"{'Running' if loaded else 'Not running'}: {LABEL}. Log: {LOG}")
        return
    if loaded:
        run("launchctl", "bootout", f"{domain}/{LABEL}")
    PLIST.unlink(missing_ok=True)
    if command == "stop":
        print(f"Stopped: {LABEL}")
        return
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(Path(__file__).resolve())],
        "EnvironmentVariables": {"PATH": os.environ["PATH"]},  # launchd has a short PATH without gh and claude
        "StartCalendarInterval": [{"Weekday": day, "Hour": h, "Minute": m} for day in range(1, 6) for h, m in TIMES],
        "StandardOutPath": str(LOG), "StandardErrorPath": str(LOG)}))
    run("launchctl", "bootstrap", domain, str(PLIST))
    print(f"Started: {LABEL}, weekdays, {len(TIMES)} times from {TIMES[0][0]:02}:{TIMES[0][1]:02} to {TIMES[-1][0]:02}:{TIMES[-1][1]:02}. Log: {LOG}")


def need_skill():
    """Stops when the skill is missing: Claude would then make up its own review, and could approve."""
    home = Path.home() / ".claude"
    if not any(p.is_file() for p in (home / "skills" / SKILL / "SKILL.md", home / "commands" / f"{SKILL}.md")):
        sys.exit(f"no {SKILL} skill in {home / 'skills'}; nothing reviewed")


def main(args):
    if args in (["stop"], ["status"]):
        return schedule(args[0])
    if args == ["start"]:
        need_skill()
        return schedule("start")
    if not args:
        need_skill()
        return review_all()
    if args[0] == "--dry-run" and len(args) <= 2:
        need_skill()
        return review_all(dry_run=True, url=args[1] if len(args) == 2 else None)
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
