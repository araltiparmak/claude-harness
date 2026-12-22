"""What the worklog tests share: made-up sessions, pull requests and Jira issues, and Base, which runs each test
with its data files in a fresh folder and no GitHub or Jira. Run the tests: python3 -m unittest discover"""
import contextlib
import io
import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import github
import inventory
import jira
import ledger
import page
import store
import tickets
import worklog as w
from settings import DEV

ISSUES = {"ABC-1": {"summary": "Export", "type": "Story", "subtask": False, "parent": ""},
          "ABC-2": {"summary": "CSV", "type": "Sub-task", "subtask": True, "parent": "ABC-1"},
          "ABC-9": {"summary": "Billing", "type": "Epic", "subtask": False, "parent": ""},
          "ABC-3": {"summary": "Typo", "type": "Bug", "subtask": False, "parent": ""},
          "ABC-4": {"summary": "Label", "type": "Bug", "subtask": False, "parent": ""},
          "ABC-5": {"summary": "Invoices", "type": "Story", "subtask": False, "parent": "ABC-9"}}


def session(n, keys=(), cost=1.0, edits=True, review=False, branches=("main",), repo="api", **more):
    return {"id": f"s{n}", "start": f"2026-11-{n:02d}T09:00:00Z", "cwd": str(DEV / repo), "title": f"Session {n}",
            "prompt": "", "keys": list(keys), "branches": list(branches), "edits": edits, "review": review,
            "cost": cost, "models": {"Opus": cost}, "subagent_cost": 0.0,
            "context": {"peak": 50_000, "avg": 30_000, "compactions": 0},
            "tokens_by_model": {"Opus": {"in": 10, "out": 10, "read": 80, "write": 10}},
            "prompts": 3, "interrupts": 0, "errors": 0, "active": 30, **more}


def pr(n, text, branch, author="me", status="merged"):
    return {"date": "2026-11-05", "repo": "api", "title": f"PR {n}", "url": f"https://github.com/acme/api/pull/{n}",
            "status": status, "author": author, "branch": branch, "text": text}


def quiet(call, *args):
    """What a call prints, as a string."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        call(*args)
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        """Every data file in a fresh folder; none of your settings, transcripts or skills, and no GitHub, Jira or
        browser. Tests change the modules only through patch, so no change outlives its test."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp = self.tmp = Path(folder.name)
        self.patch(ledger, DATA=tmp, LEDGER=tmp / "sessions.jsonl", PROJECTS=tmp / "projects",
                   CLAUDE_STATE=tmp / "claude.json")
        self.patch(store, MAPPED=tmp / "mapped.json", NOTES=tmp / "notes.json", JIRA_CACHE=tmp / "jira.json",
                   PARENTS=tmp / "parents.json", NOTED=tmp / "noted.json", BUSY=tmp / "in_progress.json",
                   PULLS=tmp / "pulls.json")
        self.patch(tickets, KEY=re.compile(r"\b(?:ABC)-\d+\b", re.I), PREFIXES="ABC", IGNORE=set(), EXCLUDE_REPOS=[],
                   TOOLING_REPOS=[])
        self.patch(inventory, SKILLS=tmp / "skills", PROJECTS=tmp / "projects", SETTINGS=tmp / "settings.json",
                   STATE=tmp / "claude-state.json", PLUGINS=tmp / "plugins")
        self.patch(page, JIRA_URL="")
        self.patch(w, DATA=tmp)
        self.patch(w.webbrowser, open=lambda uri: None)
        self.patch(github, CACHE=tmp / "commits.json")
        self.patch(jira, issue=lambda key: ISSUES[key], search=lambda condition: [], logged_in=lambda: True,
                   updated=lambda since, until: {k: {"summary": v["summary"], "type": v["type"]}
                                                 for k, v in ISSUES.items()},
                   in_progress=lambda day: {"ABC-3": {"summary": "Typo", "type": "Bug"}} if day == "2026-11-02" else {})

    def patch(self, module, **values):
        """Sets attributes of a module until the test ends."""
        patcher = mock.patch.multiple(module, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def clock(self, zone):
        """Runs the rest of the test on this computer's clock set to a time zone."""
        patch = mock.patch.dict(os.environ, TZ=zone)
        patch.start()
        self.addCleanup(time.tzset)
        self.addCleanup(patch.stop)
        time.tzset()

    def collect(self, rows, opened=(), reviewed=(), mapped=(), earlier=(), commits=()):
        ledger.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.patch(github, pull_requests=lambda since, until: {"opened": list(opened), "earlier": list(earlier),
                                                               "reviewed": list(reviewed)},
                   commit_pulls=lambda repo_dir, start, end: list(commits))
        if mapped:
            quiet(store.save, store.MAPPED, {s: w.checked(k, skip=True) for s, k in w.pairs(list(mapped), "map")})
        return w.collect("2026-11-01", "2026-11-30")
