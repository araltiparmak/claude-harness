"""Tests for worklog: the rules that would give a wrong report without an error. Every test runs on made-up data in
a temporary folder, with no GitHub, Jira or browser. Run: python3 -m unittest"""
import contextlib
import io
import json
import os
import re
import tempfile
import time
import unittest
import urllib.error
from collections import Counter
from pathlib import Path
from unittest import mock

import configure
import context
import github
import habits
import inventory
import jira
import ledger
import page
import store
import tickets
import worklog as w
from settings import DEV

REAL_ISSUE, REAL_SEARCH = jira.issue, jira.search  # Base replaces them
ISSUES = {"ABC-1": {"summary": "Export", "type": "Story", "subtask": False, "parent": ""},
          "ABC-2": {"summary": "CSV", "type": "Sub-task", "subtask": True, "parent": "ABC-1"},
          "ABC-3": {"summary": "Typo", "type": "Bug", "subtask": False, "parent": ""},
          "ABC-5": {"summary": "Invoices", "type": "Story", "subtask": False, "parent": "ABC-9"},
          "ABC-9": {"summary": "Billing", "type": "Epic", "subtask": False, "parent": ""}}


def session(n, keys=(), cost=1.0, edits=True, review=False, branches=("main",), repo="api", **more):
    return {"id": f"s{n}", "start": f"2026-11-{n:02d}T09:00:00Z", "cwd": str(DEV / repo), "title": f"Session {n}",
            "prompt": "", "keys": list(keys), "branches": list(branches), "edits": edits, "review": review,
            "cost": cost, "models": {"Opus": cost}, "subagent_cost": 0.0,
            "context": {"peak": 50_000, "avg": 30_000, "compactions": 0},
            "tokens_by_model": {"Opus": {"in": 1, "out": 10, "read": 95, "write": 4}},
            "prompts": 3, "interrupts": 0, "errors": 0, "active": 30, **more}


def pr(n, text, branch, status="merged"):
    return {"date": "2026-11-05", "repo": "api", "title": f"PR {n}", "url": f"https://github.com/acme/api/pull/{n}",
            "status": status, "author": "me", "branch": branch, "text": text}


def user(at, content, **more):
    return {"type": "user", "timestamp": f"2026-11-01T{at}Z", "cwd": "/x", "message": {"content": content}, **more}


def reply(at, n=1, tokens=10, content=(), model="claude-opus-5-5", **more):
    return {"type": "assistant", "timestamp": f"2026-11-01T{at}Z", "cwd": "/x", **more, "message": {
        "id": f"m{n}", "model": model, "content": list(content), "usage": {"input_tokens": tokens, "output_tokens": 0}}}


def quiet(call, *args):
    """What a call prints, as a string."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        call(*args)
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp = self.tmp = Path(folder.name).resolve()  # macOS: /var is a link to /private/var
        self.patch(ledger, DATA=tmp, LEDGER=tmp / "sessions.jsonl", PROJECTS=tmp / "projects",
                   CLAUDE_STATE=tmp / "claude.json")
        self.patch(store, **{name: tmp / f"{name}.json" for name in
                             ("MAPPED", "NOTES", "PARENTS", "JIRA_CACHE", "NOTED", "BUSY", "PULLS")})
        self.patch(tickets, KEY=re.compile(r"\bABC-\d+\b", re.I), PREFIXES="ABC", IGNORE={"ABC-7"}, EXCLUDE_REPOS=[],
                   TOOLING_REPOS=["dotfiles"])
        self.patch(inventory, SKILLS=tmp / "skills", PROJECTS=tmp / "projects", SETTINGS=tmp / "settings.json",
                   STATE=tmp / "state.json", PLUGINS=tmp / "plugins")
        self.patch(page, JIRA_URL="https://x.atlassian.net")
        self.patch(w, DATA=tmp)
        self.patch(w.webbrowser, open=lambda uri: None)
        self.patch(github, CACHE=tmp / "commits.json")
        self.patch(jira, issue=lambda key: ISSUES[key], search=lambda condition: [], logged_in=lambda: True,
                   updated=lambda since, until: {"ABC-3": ISSUES["ABC-3"], "XYZ-7": ISSUES["ABC-3"]},
                   in_progress=lambda day: {"ABC-3": ISSUES["ABC-3"]})

    def patch(self, module, **values):
        """Sets attributes of a module until the test ends."""
        patcher = mock.patch.multiple(module, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def collect(self, rows, opened=(), reviewed=(), commits=()):
        ledger.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.patch(github, commit_pulls=lambda repo_dir, start, end: list(commits), pull_requests=lambda since, until: {
            "opened": list(opened), "earlier": [], "reviewed": list(reviewed)})
        return w.collect("2026-11-01", "2026-11-30")

    def transcript(self, name, *lines):
        path = ledger.PROJECTS / "proj" / f"{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(d) + "\n" for d in lines))
        return path


class Ledger(Base):
    def test_a_transcript_gives_prompts_stops_errors_time_and_reviews(self):
        skill = {"type": "tool_use", "name": "Skill", "input": {"skill": "pr-review"}}
        row = ledger.Session(self.transcript(
            "t1", user("08:59:30", "<command-name>/clear</command-name>"), user("09:00:00", "Fix ABC-1 please"),
            reply("09:01:00"), user("09:02:00", [{"type": "tool_result", "is_error": True, "content": "denied"}]),
            user("09:03:00", [{"type": "text", "text": "[Request interrupted by user]"}]),
            user("10:00:30", "This session is being continued...", isCompactSummary=True), user("10:01:00", "again"),
            reply("10:01:30", 2, 0, model="<synthetic>"), reply("10:02:00", 3, content=[skill]))).result()
        self.assertEqual((row["prompts"], row["interrupts"], row["errors"], row["review"]), (2, 1, 1, True))
        self.assertEqual((row["active"], row["prompt"], row["keys"]), (5.0, "Fix ABC-1 please", ["ABC-1"]))
        self.assertEqual((list(row["models"]), row["context"]["avg"]), (["Opus"], 10))

    def test_a_reply_counts_for_the_last_repo_a_tool_call_named(self):
        for repo in ("api", "dotfiles"):
            (self.tmp / repo).mkdir()
        self.patch(ledger, DEV=self.tmp)
        self.patch(habits, TOOLING_REPOS=["dotfiles"])
        edit = {"type": "tool_use", "name": "Edit", "input": {"file_path": f"{self.tmp}/dotfiles/zshrc"}}
        command = f"cd {self.tmp}/api; cat {self.tmp}/notes.md"
        shell = {"type": "tool_use", "name": "Bash", "input": {"command": command}}
        row = ledger.Session(self.transcript(
            "t1", reply("09:00:00", 1, cwd=str(self.tmp / "api")), reply("09:01:00", 2, content=[edit]),
            reply("09:02:00", 3), reply("09:03:00", 4, content=[shell]))).result()
        self.assertEqual(row["repos"], {"api": 0.5, "dotfiles": 0.5})
        self.assertEqual(habits.measures([row, session(2)])["tooling"], 0.5)  # session 2 has no repos: not counted

    def test_prices_come_from_models_json_and_an_unlisted_model_is_priced_as_the_default(self):
        usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000,
                 "cache_creation_input_tokens": 1_000_000, "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}}
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-sonnet-5-5-20261101"}), 2 + 10 + 0.10 + 4)
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-opus-5-5", "speed": "fast"}), 8 + 40 + 0.40 + 16)
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-new-9"}),
                               ledger.price({**usage, "model": "claude-opus-5-5"}))

    def test_the_hook_and_the_report_take_claude_codes_figures_unless_they_count_less(self):
        def use(usd, tokens):
            return {"lastModelUsage": {"claude-opus-5-5": {"costUSD": usd, "inputTokens": tokens}}}
        side = reply("09:00:00", 2, 100_000, isSidechain=True)
        hooked = self.transcript("s1", reply("09:00:00", 1, 100_000), side)  # $0.40 a reply at list prices
        self.transcript("s2", reply("09:00:00", 1, 100_000))
        ledger.CLAUDE_STATE.write_text(json.dumps({"projects": {"/a": {"lastSessionId": "s1", **use(1.0, 250_000)},
                                                                "/b": {"lastSessionId": "s2", **use(0.1, 25_000)}}}))
        self.patch(w.os, fork=lambda: 0, setsid=lambda: None)  # what runs detached runs here
        self.patch(w.sys, stdin=io.StringIO(json.dumps({"transcript_path": str(hooked)})))
        w.record([])
        row = json.loads(ledger.LEDGER.read_text())
        self.assertEqual((row["cost"], row["subagent_cost"], row["tokens_by_model"]["Opus"]["in"]), (1.0, 0.5, 250_000))
        for state in (ledger.CLAUDE_STATE.read_text(), "{}"):  # replaced later; the ledger keeps them
            ledger.CLAUDE_STATE.write_text(state)
            self.assertEqual({r["id"]: r["cost"] for r in ledger.refresh()}, {"s1": 1.0, "s2": 0.4})
        self.assertEqual(len(ledger.LEDGER.read_text().splitlines()), 2)  # one row per session


class Sorting(Base):
    def test_every_session_lands_in_one_place_and_the_page_adds_up_to_the_total(self):
        quiet(store.save, store.MAPPED, {"s6": "ABC-3", "s7": "ABC-3", "s4": "ABC-3"})
        data = self.collect([
            session(1, ["ABC-9"], 2.0), session(2, ["ABC-5"], 3.0),  # a story counts for its epic
            session(3, ["ABC-9", "abc-2"]),  # a sub-task wins over an epic, and counts for its parent
            session(4, edits=False, review=True), session(5, repo="dotfiles"),
            session(6, repo="tools"), session(7, ["ABC-1"]),  # mapped, but a rule wins over map
            session(8, ["ABC-7"], repo="tools")])  # an ignored key
        found = {t.key: (t.cost, t.own.cost, {k: s.cost for k, s in t.subs.items()}) for t in data["tickets"]}
        self.assertEqual(found, {"ABC-9": (5.0, 2.0, {"ABC-5": 3.0}), "ABC-1": (2.0, 1.0, {"ABC-2": 1.0}),
                                 "ABC-3": (1.0, 1.0, {})})
        self.assertEqual((data["reviews"].cost, list(data["tooling"]), [r["id"] for r in data["unmapped"]]),
                         (1.0, ["dotfiles"], ["s8"]))
        self.assertAlmostEqual(sum(g["cost"] for g in page.Page(data).groups.values()), data["total"])

    def test_a_session_takes_the_ticket_of_its_branchs_or_its_commits_pull_request(self):
        there = {**session(2, repo="tools"), "cwd": str(self.tmp), "end": "2026-11-02T10:00:00Z"}
        data = self.collect([session(1, branches=["feature-x"]), there],
                            opened=[pr(4, "fixes ABC-1", "feature-x")], commits=["Fix label\nfix-label\nCloses ABC-3"])
        self.assertEqual({t.key: [p["title"] for p in t.own.prs] for t in data["tickets"]},
                         {"ABC-1": ["PR 4"], "ABC-3": []})

    def test_an_unknown_key_leaves_jira_on_and_a_refused_login_saves_nothing(self):
        def issue(key):
            if key not in ISSUES:
                raise urllib.error.HTTPError(key, 404, "Not Found", {}, io.BytesIO())
            return ISSUES[key]
        self.patch(jira, issue=issue)
        data = self.collect([session(1, ["ABC-404"]), session(2, ["ABC-1"])])
        self.assertEqual({t.key: t.own.summary for t in data["tickets"]}, {"ABC-404": "", "ABC-1": "Export"})
        self.patch(jira, logged_in=lambda: False)  # Jira answers 404 to an anonymous call, for every key
        issues = tickets.Jira()
        quiet(issues.issue, "ABC-405")
        self.assertTrue(issues.down)
        self.assertNotIn("ABC-405", issues.cache)

    def test_an_issue_without_the_label_shows_by_key_only(self):
        fields = {"summary": "Mail to Jane Doe", "issuetype": {"name": "Story"}, "labels": ["backend"]}
        asked = []
        self.patch(jira, call=lambda path, body=None: asked.append(body) or {"fields": fields, "issues": [
            {"key": "ABC-3", "fields": fields}]})
        self.patch(jira, issue=REAL_ISSUE, search=REAL_SEARCH, settings={**jira.settings, "jira_label": "public"})
        (t,) = self.collect([session(1, ["ABC-3"])])["tickets"]
        self.assertEqual((t.key, t.own.summary, t.own.type), ("ABC-3", "", ""))
        self.assertEqual(jira.search("x"), [])
        self.assertIn('labels = "public"', asked[-1]["jql"])
        fields["labels"].append("public")
        self.assertEqual(jira.issue("ABC-3")["summary"], "Mail to Jane Doe")
        fields["labels"].clear()
        jira.settings["jira_label"] = ""  # reads every issue
        self.assertEqual(jira.issue("ABC-3")["summary"], "Mail to Jane Doe")
        self.assertEqual(len(jira.search("x")), 1)
        self.assertNotIn("labels", asked[-1]["jql"])


class Report(Base):
    def test_the_page_shows_every_section(self):
        used = {"skill": {"pr": 1}, "mcp": {"context7": 4}, "agent": {"Explore": 2}}
        data = self.collect([session(1, ["ABC-1"], page.SMALL, used=used), session(2, ["ABC-3"], 1.5), session(3),
                             session(4, edits=False, review=True)],
                            opened=[pr(4, "ABC-1", "x"), pr(5, "Bump", "y")], reviewed=[pr(6, "Cache", "z", "open")])
        data["notes"] = {"ABC-1": "Shipped the export."}
        text = page.Page(data).write(self.tmp / "report.html").read_text()
        for part in ("Nothing to change this period", "Using Claude well", "Overview", "Shipped the export.",
                     "Smaller tickets", "Pull requests without a ticket", "Other work", "Code reviews",
                     "Tokens and context", "context7", "$8.50", "1.0h", "https://x.atlassian.net/browse/ABC-1"):
            self.assertIn(part, text)

    def test_tips_show_only_past_their_lines_and_with_enough_sessions(self):
        heavy = {"context": {"peak": 150_000, "avg": 90_000, "compactions": 1}, "edits": False}
        rows = [session(n, **heavy) for n in range(1, 7)]
        found = " ".join(f for f, _ in habits.tips(habits.measures(rows)))
        for words in ("changed no files", "compacted"):
            self.assertIn(words, found)
        self.assertEqual(habits.tips(habits.measures(rows[:4])), [])
        self.assertEqual(habits.tips(habits.measures([session(n) for n in range(1, 7)])), [])

    def test_prepare_offers_what_to_decide_and_writes_the_report_when_nothing_is_left(self):
        long_id = "0a1b2c3d-1111-2222-3333-444455556666"
        self.collect([session(1, ["ABC-1"], 2.0), {**session(2, repo="tools"), "id": long_id},
                      session(3, repo="tools")])
        found = json.loads(quiet(w.prepare, ["2026-11-01"]))
        self.assertEqual([s["id"] for s in found["sessions"]], ["0a1b2c3d", "s3"])  # map takes the start of an id
        self.assertEqual(found["assigned"], {"ABC-3": "Typo"})  # not XYZ-7: map would refuse it
        quiet(w.save_tickets, ["0a1b2c3d", "-", "s3", "abc-1"])
        self.assertEqual(store.saved(store.MAPPED), {long_id: "-", "s3": "ABC-1"})
        self.assertIn(f"Page: {self.tmp / 'report.html'}", quiet(w.prepare, ["2026-11-01"]))
        with self.assertRaises(SystemExit):
            w.checked("XYZ-1")


class Setup(Base):
    def test_setup_finds_the_prefixes_and_adds_the_hook_once(self):
        file, claude = self.tmp / "worklog.json", self.tmp / "settings.json"
        claude.write_text('{"model": "opus"}')
        self.patch(configure, FILE=file, CLAUDE_SETTINGS=claude, settings=dict(configure.settings))
        self.patch(configure.subprocess, run=lambda *a, **k: None)  # the check that ends setup
        self.patch(jira, search=lambda condition: [{"key": "ABC-1"}, {"key": "XYZ-2"}, {"key": "ABC-3"}])
        with mock.patch.dict(os.environ, JIRA_API_TOKEN="t"):
            for answers in (["x.atlassian.net", "me@x.com", "-", "", "", ""], ["", "", "", "", ""]):  # then all as before
                quiet(lambda replies: configure.setup("/x/worklog.py", ask=lambda q: next(replies)), iter(answers))
        mine, saved = json.loads(file.read_text()), json.loads(claude.read_text())
        self.assertEqual((mine["jira_url"], mine["jira_email"], mine["jira_label"], mine["jira_prefixes"]),
                         ("https://x.atlassian.net", "me@x.com", "", ["ABC", "XYZ"]))
        self.assertEqual(saved, {"model": "opus", "cleanupPeriodDays": 90, "hooks": {"SessionEnd": [
            {"hooks": [{"type": "command", "command": "python3 /x/worklog.py record"}]}]}})


class GitHub(Base):
    def test_your_pull_requests_split_into_opened_and_earlier_by_local_day(self):
        def node(n, created, reviews=()):
            return {"title": f"PR {n}", "url": f"https://github.com/acme/api/pull/{n}", "state": "MERGED",
                    "isDraft": False, "createdAt": created, "headRefName": f"b{n}", "body": "",
                    "author": {"login": "me"}, "repository": {"name": "api"}, "commits": {"nodes": []},
                    "reviews": {"nodes": [{"author": {"login": "me"}, "submittedAt": t} for t in reviews]}}
        self.addCleanup(time.tzset)
        zone = mock.patch.dict(os.environ, TZ="Europe/Berlin")  # UTC+1 in November
        zone.start()
        self.addCleanup(zone.stop)
        time.tzset()
        mine = [node(1, "2026-10-20T09:00:00Z"), node(2, "2026-10-31T23:30:00Z"), node(3, "2026-11-30T23:30:00Z")]
        theirs = [node(4, "2026-11-02T09:00:00Z", ["2026-11-03T09:00:00Z", None])]  # None: a review still pending
        self.patch(github, search=lambda q: ("me", theirs if "reviewed-by" in q else mine))
        found = github.pull_requests("2026-11-01", "2026-11-30")
        self.assertEqual({kind: [(p["title"], p["date"]) for p in prs] for kind, prs in found.items()},
                         {"opened": [("PR 2", "2026-11-01")], "earlier": [("PR 1", "2026-10-20")],
                          "reviewed": [("PR 4", "2026-11-03")]})


class Context(Base):
    def test_the_table_lists_what_loads_and_what_turns_the_unused_off(self):
        def skill(folder, description, more=""):
            folder.mkdir(parents=True)
            file = folder / "SKILL.md"
            file.write_text(f"---\nname: {folder.name}\ndescription: {description}\n{more}---\nBody\n")
            os.utime(file, (0, 0))  # added long ago: not new
        for name, size in (("deck", 400), ("pr", 30)):
            skill(self.tmp / "skills" / name, "x" * size)
        skill(self.tmp / "skills" / "typed", "x" * 400, "disable-model-invocation: true\n")  # adds nothing
        skill(self.tmp / "cf" / "skills" / "workers", "x" * 200)
        inventory.PLUGINS.mkdir()
        (inventory.PLUGINS / "installed_plugins.json").write_text(json.dumps({"plugins": {"cloudflare@cf": [
            {"scope": "project", "projectPath": "/dev/lab", "installPath": str(self.tmp / "cf")}]}}))
        self.transcript("s1", {"type": "attachment", "attachment": {
            "type": "mcp_instructions_delta", "addedNames": ["claude.ai Context7"], "addedBlocks": ["x" * 100]}})
        rows = context.rows(Counter({"pr": 2}), {"pr": "2026-11-03"})
        self.assertEqual([(r.name, r.kind, r.tokens, r.uses) for r in rows], [
            ("deck", "local", 135, 0), ("cloudflare", "plugin, project", 69, 0),
            ("claude.ai Context7", "mcp, claude.ai", 34, 0), ("pr", "local", 11, 2)])
        text = context.table(rows, 90)
        for part in ("3 of 4 unused in the last 90 days", "about 169 tokens per session, plus 69 in each /dev/lab",
                     'skillOverrides: "deck": "off"\n', 'deniedMcpServers: {"serverName": "claude.ai Context7"}',
                     "run in /dev/lab: claude plugin disable cloudflare@cf --scope project"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
