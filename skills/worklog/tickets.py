"""Sorts the period's sessions and pull requests into Jira tickets: collect gives every session one place, a ticket,
code reviews, tooling or other work. Jira is the cached view of the issues that jira.py fetches."""
import re
import sys
import time
import urllib.error
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import github
import jira
import ledger
import store
from ledger import cost, models_of, repo_of
from settings import settings

EXCLUDE_REPOS, TOOLING_REPOS = settings["exclude_repos"], settings["tooling_repos"]
PREFIXES = "|".join(re.escape(p) for p in settings["jira_prefixes"])
KEY = re.compile(rf"\b(?:{PREFIXES})-\d+\b", re.I) if PREFIXES else re.compile(r"[^\s\S]")  # never matches
IGNORE = {k.upper() for k in settings["ignore_keys"]}  # keys in skills and docs, such as examples: never a ticket
UNKNOWN_DAYS = 30  # days a key Jira did not know is not asked again
PULLS_FRESH = 15 * 60  # seconds report reuses pulls.json


# ---- Jira

class Jira:
    """Jira issues through jira.py, cached in jira.json. Stops asking after the first failure, except for a key
    Jira does not know (see fetch)."""

    def __init__(self):
        self.cache = store.saved(store.JIRA_CACHE)
        self.down = not PREFIXES
        self.unknown = set()  # keys Jira refused in this run
        self.parents = store.saved(store.PARENTS)  # {child: parent} saved with the parent command

    def ask(self, call, *args):
        if self.down:
            return None
        try:
            return call(*args)
        except Exception as err:  # not set up, not reachable, login refused
            print(f"note: Jira is not answering ({err}); tickets are shown by key only\n", file=sys.stderr)
            self.down = True

    def issue(self, key):
        """Summary, type, whether it is a sub-task, and parent of one issue; {} when Jira cannot say."""
        known = self.cache.get(key, {})
        if "subtask" not in known and key not in self.unknown and not self.recent(known):
            found = self.ask(self.fetch, key)
            if found:
                self.cache[key] = {"refused": str(date.today())} if found.get("refused") else found
        found = self.cache.get(key, {})
        return {} if "unknown" in found or "refused" in found else found

    @staticmethod
    def recent(known):
        """Whether Jira did not know the key less than UNKNOWN_DAYS ago, or refused it today: an issue without the
        non-personal-data label (jira.SAFE_LABEL) gives only its key, and is asked again the next day, in case the
        label was added."""
        if "unknown" in known:
            return str(date.today() - timedelta(days=UNKNOWN_DAYS)) < known["unknown"]
        return known.get("refused") == str(date.today())

    def fetch(self, key):
        """One issue. When the command fails for it but Jira still takes the login, Jira does not know the key (a
        typo, an example in a prompt, a deleted issue): it is skipped, and jira.json keeps it for UNKNOWN_DAYS so
        later runs do not ask again. Jira stays on for the other keys."""
        try:
            return jira.issue(key)
        except urllib.error.HTTPError as err:
            err.close()  # the answer's body, unread
            if err.code != 404:
                raise
            if not jira.logged_in():  # raises when Jira itself is not answering
                raise RuntimeError("Jira does not take the login, so it hides every issue; run worklog.py check")
            self.unknown.add(key)
            self.cache[key] = {"unknown": str(date.today())}
            return None

    def parent(self, key):
        """The parent of a key: the one saved with the parent command, else the parent Jira gives (a sub-task's
        parent, a story's epic); '' when it has none."""
        return self.parents.get(key) or self.issue(key).get("parent", "")

    def top(self, key):
        """The ticket the report shows for a key: the last parent up its chain, else the key itself. So a child's
        work shows in the box of its parent, together with the parent's own work. A loop in the chain stops at
        the key where it closes."""
        seen = set()
        while key and key not in seen:
            seen.add(key)
            up = self.parent(key)
            if not up:
                break
            key = up
        return key

    def pick(self, keys):
        """One key for the keys a session or pull request names: the first main ticket, else the first
        sub-task. An epic is taken only when nothing else is named."""
        def rank(key):
            issue = self.issue(key)
            if issue.get("type", "").lower() == "epic":
                return 2
            return 1 if issue.get("subtask") else 0
        return min(keys, key=rank, default="")

    def save(self):
        if self.cache:
            store.write(store.JIRA_CACHE, self.cache)


# ---- the rules for one session

def keys_in(text):
    """The ticket keys in a text, in upper case, without the ignored keys."""
    return list(dict.fromkeys(k.upper() for k in KEY.findall(text) if k.upper() not in IGNORE))


def keys_of(row):
    """The ticket keys a session names, filtered by the prefixes configured now; its branches and its title are
    scanned again, so a prefix added later also counts for sessions recorded before."""
    return keys_in(" ".join([*row["keys"], *row["branches"], row.get("title") or ""]))


def reviewed(row):
    """Whether a session reviewed a pull request: the ledger says so, or it ran a review skill or slash command
    (REVIEW_SKILLS), which also counts for sessions recorded before that skill was known."""
    used = row.get("used", {})
    return row["review"] or any(ledger.is_review_skill(name) for kind in ("skill", "command")
                                for name in used.get(kind, {}))


def later_branches(row):
    """The branches the session's branches became afterwards (github.successors), followed a few steps."""
    if not row.get("cwd") or not Path(row["cwd"]).is_dir():
        return []
    after, found = github.successors(row["cwd"]), []
    for b in row["branches"]:
        for _ in range(5):  # a chain of renames; also stops a loop
            b = after.get(b)
            if not b or b in found or b in row["branches"]:
                break
            found.append(b)
    return found


def ticket(row, by_branch, issues):
    """The key the rules give a session: Jira.pick of the keys it names, else the ticket of a
    pull request from one of its branches or from a branch one of them became later (later_branches), else
    Jira.pick of the keys in the pull requests that hold the commits you made in its repo while it ran. A branch
    name alone settles it when it names one ticket; otherwise the repo must match too. collect falls back to the
    key saved with map."""
    keys = keys_of(row)
    if keys:
        return issues.pick(keys)
    for b in row["branches"] + later_branches(row):
        if (repo_of(row), b) in by_branch:
            return by_branch[repo_of(row), b]
        if len(by_branch.get(b, ())) == 1:
            return next(iter(by_branch[b]))
    if PREFIXES and row.get("end") and Path(row["cwd"] or "/nowhere").is_dir():
        found = keys_in(" ".join(github.commit_pulls(row["cwd"], row["start"], row["end"])))
        if found:
            return issues.pick(found)
    return ""


# ---- what a ticket holds

class Work:
    """The days, cost, cost per model, active minutes, session titles and pull requests of some sessions: one
    ticket or sub-task (its key and Jira issue), the code reviews, or the other work in one repo. mapped counts the
    sessions that came from map."""

    def __init__(self, key="", issue=None):
        issue = issue or {}
        self.key, self.summary, self.type = key, issue.get("summary", ""), issue.get("type", "")
        self.days, self.cost, self.models, self.prs = set(), 0.0, defaultdict(float), []
        self.minutes, self.titles, self.mapped = 0.0, [], 0

    def add(self, row, mapped=False):
        self.days.add(row["day"])
        self.cost += cost(row)
        self.minutes += row.get("active", 0)
        self.titles.append(row["title"] or row["prompt"])
        self.mapped += mapped
        for model, usd in models_of(row).items():
            self.models[model] += usd


class Ticket:
    """A ticket: its own work, the work of its child tickets (sub-tasks, an epic's stories, and parents saved with
    the parent command), and the repos of all of them. Its cost and time include the children."""

    def __init__(self, key, issues):
        self.key, self.issues, self.own, self.subs, self.repos = key, issues, Work(key, issues.issue(key)), {}, {}

    def part(self, key):
        if key == self.key:
            return self.own
        if key not in self.subs:
            self.subs[key] = Work(key, self.issues.issue(key))
        return self.subs[key]

    @property
    def works(self):
        """Its own work, then its children, the most expensive first."""
        return [self.own] + sorted(self.subs.values(), key=lambda w: -w.cost)

    @property
    def cost(self):
        return sum(w.cost for w in self.works)

    @property
    def minutes(self):
        return sum(w.minutes for w in self.works)


# ---- the period

def in_period(rows, since, until):
    """The sessions that started in the period, oldest first, each given its local day, and the cost of those in
    exclude_repos."""
    for r in rows:
        r["day"] = ledger.local_day(r["start"])
    rows = sorted((r for r in rows if since <= r["day"] <= until), key=lambda r: r["start"])
    excluded = sum(cost(r) for r in rows if repo_of(r) in EXCLUDE_REPOS)
    return [r for r in rows if repo_of(r) not in EXCLUDE_REPOS], excluded


def pull_requests(since, until, reuse=False):
    """github.pull_requests, saved in pulls.json. With reuse, the saved ones when they are for the same period and
    less than PULLS_FRESH seconds old, so report right after prepare does not ask GitHub again."""
    if reuse:
        last = store.saved(store.PULLS)
        if (last.get("since"), last.get("until")) == (since, until) and time.time() - last.get("at", 0) < PULLS_FRESH:
            return last["prs"]
    prs = github.pull_requests(since, until)
    store.write(store.PULLS, {"since": since, "until": until, "at": time.time(), "prs": prs})
    return prs


def name_pulls(prs, issues):
    """Gives each pull request the key it is about (sub) and the ticket above that key (ticket), '' when it names
    none. Returns the tickets by branch, for the rule ticket: {(repo, branch): ticket, branch: {the tickets of all
    pull requests from a branch of that name}}."""
    by_branch = {}
    for pr in prs:
        pr["sub"] = issues.pick(keys_in(pr["text"]))
        pr["ticket"] = issues.top(pr["sub"])
        if pr["ticket"]:
            by_branch[pr["repo"], pr["branch"]] = pr["ticket"]
            by_branch.setdefault(pr["branch"], set()).add(pr["ticket"])
    return by_branch


def collect(since, until, reuse=False):
    """The period's sessions sorted into tickets, as plain data. Every session lands in exactly one place: a
    ticket, code reviews, tooling (a session in tooling_repos with no ticket), or other work. reuse: see
    pull_requests."""
    recorded = ledger.refresh()
    rows, excluded = in_period(recorded, since, until)
    if not rows:
        sys.exit(f"no sessions from {since} to {until}")
    prs = {kind: [pr for pr in found if pr["repo"] not in EXCLUDE_REPOS]
           for kind, found in pull_requests(since, until, reuse).items()}
    issues, chosen = Jira(), store.saved(store.MAPPED)
    by_branch = name_pulls(prs["opened"] + prs["earlier"], issues)
    tickets, reviews, unmapped = {}, Work(), []
    other, tooling = defaultdict(Work), defaultdict(Work)  # {repo: Work}

    def part(key, repo):
        """Where the work on a key goes: its part of the box of its ticket, which also gets the repo."""
        top = issues.top(key)
        if top not in tickets:
            tickets[top] = Ticket(top, issues)
        tickets[top].repos[repo] = None
        return tickets[top].part(key)

    for row in rows:  # the first rule that matches wins, in the order of the README
        repo, named, mapped = repo_of(row), ticket(row, by_branch, issues), chosen.get(row["id"], store.SKIP)
        if named:
            part(named, repo).add(row)
        elif reviewed(row) and not row["edits"]:
            reviews.add(row)
        elif mapped != store.SKIP:
            part(mapped, repo).add(row, mapped=True)
        elif repo in TOOLING_REPOS:
            tooling[repo].add(row)
        else:
            other[repo].add(row)
            unmapped.append(row)
    for pr in prs["opened"]:  # the earlier ones only lent their branches
        if pr["ticket"]:
            part(pr["sub"], pr["repo"]).prs.append(pr)
    issues.save()
    return {"since": since, "until": until, "rows": rows, "other": other, "tooling": tooling, "unmapped": unmapped,
            "prs": prs, "reviews": reviews, "sessions": len(rows), "total": sum(cost(r) for r in rows),
            "excluded": excluded, "recorded": recorded,  # recorded: every session in the ledger
            "guessed": sum((Counter(r.get("guessed")) for r in rows), Counter()),
            "minutes": sum(r.get("active", 0) for r in rows), "timed": sum("active" in r for r in rows),
            "notes": store.saved(store.NOTES), "jira": issues, "tickets": list(tickets.values())}
