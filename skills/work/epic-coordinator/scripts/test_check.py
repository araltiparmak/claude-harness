"""Tests for check.py and epic.py, against a made-up GitHub. Run them: python3 -m unittest discover"""
import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import check
import epic

CONFIG = {"owner": "acme", "tickets": ["ABC-1", "ABC-2"], "hours": [10, 16],
          "tasks": {"1": {"name": "Export", "repos": ["api"]}, "2": {"name": "Page", "repos": ["web"]}}}


class GitHub:
    """Answers the gh calls of check.py from the pull requests and branches a test sets."""

    def __init__(self):
        self.prs, self.branches, self.unlisted, self.reads, self.calls = {}, {}, set(), [], []

    def set(self, key, **facts):
        """Adds a pull request, or changes one without moving its updatedAt."""
        self.prs[key] = {**self.prs.get(key, {
            "title": "ABC-1 Export", "head": f"feat/{key.replace('#', '-')}", "base": "main", "state": "OPEN",
            "draft": False, "review": None, "mergeable": "MERGEABLE", "ci": "SUCCESS",
            "updated": "2026-12-01T09:00:00Z", "threads": []}), **facts}

    def __call__(self, *args):
        self.calls.append(args)
        if args[:2] == ("api", "user"):
            return "me\n"
        if args[:2] == ("api", "--paginate"):
            return "".join(f"{b}\n" for b in self.branches.get(args[2].split("/")[2], []))
        if args[:2] == ("pr", "list"):
            repo = args[3].split("/")[1]
            return json.dumps([{"number": int(key.split("#")[1]), "title": pr["title"], "headRefName": pr["head"],
                                "updatedAt": pr["updated"]}
                               for key, pr in self.prs.items()
                               if key.startswith(repo + "#") and key not in self.unlisted])
        fields = dict(a.split("=", 1) for a in args[3::2])
        key = f"{fields['r']}#{fields['n']}"
        self.reads.append(key)
        pr = self.prs[key]
        mergeable = pr["mergeable"].pop(0) if isinstance(pr["mergeable"], list) else pr["mergeable"]
        checks = {"state": pr["ci"]} if pr["ci"] else None
        return json.dumps({"data": {"repository": {"pullRequest": {
            "state": pr["state"], "isDraft": pr["draft"], "reviewDecision": pr["review"], "mergeable": mergeable,
            "updatedAt": pr["updated"], "baseRefName": pr["base"], "headRefName": pr["head"], "title": pr["title"],
            "url": f"https://github.com/acme/{fields['r']}/pull/{fields['n']}",
            "commits": {"nodes": [{"commit": {"statusCheckRollup": checks}}]},
            "reviewThreads": {"nodes": pr["threads"]}}}}})


def thread(by, hours, resolved=False):
    at = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"isResolved": resolved, "path": "a.py", "line": 3,
            "comments": {"nodes": [{"author": {"login": by}, "createdAt": at, "bodyText": "Why?\nTell me."}]}}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "demo"
        self.folder.mkdir()
        self.github = GitHub()
        for module in (check, epic):
            self.patch(module, EPICS=Path(folder.name), gh=self.github)
        self.patch(check.time, sleep=lambda seconds: None)
        self.config()

    def patch(self, module, **values):
        patcher = mock.patch.multiple(module, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def config(self, **changes):
        (self.folder / "epic.json").write_text(json.dumps({**CONFIG, **changes}))

    def state(self):
        return json.loads((self.folder / "state.json").read_text())

    def run_check(self, *options):
        """The lines one run prints."""
        self.github.reads.clear()
        self.github.calls.clear()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check.main(["demo", *options])
        return out.getvalue().splitlines()

    def settled(self):
        """Runs the check twice: every fact is known and today's usage is on the page."""
        self.run_check()
        self.run_check("--usage-done")


class Changes(Base):
    def test_the_first_run_reports_everything_and_a_quiet_one_prints_one_line(self):
        self.github.set("api#7")
        self.assertEqual(self.run_check(), ["NEW api#7 ABC-1 Export (open)", "STATUS task-1 - -> wip",
                                            "STATUS task-2 - -> todo", "USAGE due"])
        self.assertEqual(self.run_check(), ["USAGE due"])
        self.assertEqual(self.run_check("--usage-done"), [])
        (line,) = self.run_check()
        self.assertRegex(line, r"^No change since \w{3} \d\d:\d\d\.$")

    def test_a_check_that_finishes_without_a_commit_is_seen(self):
        self.github.set("api#7", ci="FAILURE")
        self.assertIn("BLOCKER api#7 ci-red https://github.com/acme/api/pull/7/checks", self.run_check())
        self.settled()
        self.github.set("api#7", ci="SUCCESS")
        self.assertEqual(self.run_check(), ["CHANGE api#7 ci red -> green", "SOLVED api#7 ci-red"])

    def test_a_conflict_that_starts_when_the_base_moves_is_seen(self):
        self.github.set("api#7")
        self.settled()
        self.github.set("api#7", mergeable="CONFLICTING")
        self.assertEqual(self.run_check(), ["BLOCKER api#7 conflict base main"])

    def test_an_unknown_merge_is_asked_again_and_then_keeps_the_last_answer(self):
        self.github.set("api#7", mergeable="CONFLICTING")
        self.settled()
        for answers in (["UNKNOWN", "CONFLICTING"], ["UNKNOWN"] * 3):
            self.github.set("api#7", mergeable=list(answers))
            self.assertIn("No change", self.run_check()[0])  # no SOLVED line for a conflict that may still be there
            self.assertEqual(self.github.reads, ["api#7"] * len(answers))

    def test_a_merged_pr_is_read_again_only_when_it_moved(self):
        self.github.set("api#7", state="MERGED")
        self.github.set("api#8", state="CLOSED")
        self.settled()
        self.run_check()
        self.assertEqual(self.github.reads, [])
        self.github.set("api#8", state="OPEN", updated="2026-12-02T09:00:00Z")
        self.assertIn("CHANGE api#8 state CLOSED -> OPEN", self.run_check())

    def test_an_open_pr_older_than_the_listing_is_still_read(self):
        self.github.set("api#7")
        self.settled()
        self.github.unlisted.add("api#7")
        self.github.set("api#7", state="MERGED")
        self.assertEqual(self.run_check(), ["CHANGE api#7 state OPEN -> MERGED", "STATUS task-1 wip -> done"])
        self.run_check()
        self.assertEqual(self.github.reads, [])

    def test_a_repo_that_two_tasks_use_is_asked_once(self):
        self.config(tasks={"1": {"name": "Export", "repos": ["api"]}, "2": {"name": "Page", "repos": ["api", "web"]}})
        self.run_check()
        self.assertEqual([args[3] for args in self.github.calls if args[0] == "pr"], ["acme/api", "acme/web"])

    def test_a_ticket_key_does_not_match_a_longer_one(self):
        self.github.set("api#7", title="ABC-12 Other", head="feat/ABC-12")
        self.github.set("api#8", title="No key", head="feat/abc-2_export")
        self.assertIn("NEW api#8 No key (open)", self.run_check())
        self.assertEqual(list(self.state()["prs"]), ["api#8"])
        self.assertTrue(epic.names_ticket({"tickets": ["ABC-"]}, "abc-12"))  # a whole project still works
        self.assertFalse(epic.names_ticket({"tickets": []}, "ABC-1"))

    def test_a_state_file_of_an_older_version_still_works(self):
        self.github.set("api#7", ci="FAILURE")
        self.settled()
        old = {**self.state(), "lastRun": "Mon 10:00", "prevRun": "Mon 10:00"}
        (self.folder / "state.json").write_text(json.dumps(old))
        self.assertEqual(self.run_check(), ["No change since Mon 10:00."])

    def test_a_failed_gh_call_stops_the_check_and_keeps_the_state(self):
        self.github.set("api#7")
        self.settled()
        before = self.state()
        self.patch(epic.subprocess, run=lambda *args, **options: mock.Mock(returncode=1, stderr="no network\n"))
        self.patch(check, gh=GH)
        with self.assertRaises(SystemExit) as stop:
            self.run_check()
        self.assertEqual(stop.exception.code, "gh pr list failed: no network")
        self.assertEqual(self.state(), before)


class Rules(Base):
    def test_a_thread_blocks_when_someone_else_has_waited_two_hours(self):
        self.github.set("api#7", threads=[thread("ann", 1), thread("me", 5), thread("ann", 5, resolved=True)])
        self.assertNotIn("BLOCKER", "\n".join(self.run_check()))
        self.assertEqual(len(self.state()["prs"]["api#7"]["threads"]), 1)
        self.github.set("api#7", threads=[thread("ann", 3)])
        self.assertIn("BLOCKER api#7 thread a.py:3 ann: Why? Tell me.", self.run_check())

    def test_a_merged_base_pr_asks_for_a_rebase(self):
        self.github.set("api#7", head="base", state="MERGED", ci="FAILURE")  # a merged PR has no blockers of its own
        self.github.set("api#8", base="base")
        blocked = [line for line in self.run_check() if line.startswith("BLOCKER")]
        self.assertEqual(blocked, ["BLOCKER api#8 rebase base PR api#7 merged"])

    def test_a_branch_without_a_pr_and_a_green_draft_are_nudged_once(self):
        self.github.set("api#7", head="feat/ABC-1", draft=True)
        self.github.branches = {"api": ["main", "feat/ABC-1", "ABC-2-csv"], "web": ["feat/ABC-1"]}
        nudged = [line for line in self.run_check() if line.startswith("NUDGE")]
        no_pr = "no-pr the branch is pushed and has no PR: open a draft PR"
        self.assertEqual(nudged, [f"NUDGE api:ABC-2-csv {no_pr}", f"NUDGE web:feat/ABC-1 {no_pr}",
                                  "NUDGE api#7 ready CI is green and the PR is a draft: check it, then mark it ready"])
        self.assertEqual(self.run_check(), ["USAGE due"])

    def test_a_task_is_done_when_every_repo_has_a_merged_pr(self):
        self.config(tasks={"1": {"name": "Export", "repos": ["api", "web"]}})
        self.github.set("api#7", state="MERGED")
        self.github.set("web#1", state="CLOSED")
        self.assertIn("STATUS task-1 - -> wip", self.run_check())  # a PR closed without a merge delivers nothing
        self.github.set("web#2", state="MERGED")
        self.assertIn("STATUS task-1 wip -> done", self.run_check())

    def test_a_pr_in_a_shared_repo_leaves_the_status_to_the_user(self):
        self.config(tasks={"1": {"name": "Export", "repos": ["api"]}, "2": {"name": "Page", "repos": ["api", "web"]}})
        self.assertIn("STATUS task-2 - -> todo", self.run_check())  # no PR anywhere: nothing has started
        self.github.set("api#7")
        lines = self.run_check()
        self.assertNotIn("STATUS", "\n".join(lines))
        self.assertIn("NUDGE task-2 status-by-hand it shares a repo with another task: set its status on the page",
                      lines)
        self.github.set("web#1")
        self.assertIn("STATUS task-2 todo -> wip", self.run_check())  # its own repo has an open PR
        self.github.set("web#1", state="MERGED")
        self.assertNotIn("STATUS", "\n".join(self.run_check()))  # done or not: only the user knows

    def test_the_summary_groups_every_pr_by_task(self):
        self.github.set("api#7", ci="FAILURE", review="CHANGES_REQUESTED", threads=[thread("ann", 1)])
        self.github.set("api#8", draft=True, ci=None)
        self.github.set("web#1", state="CLOSED")
        self.github.branches = {"web": ["ABC-2"]}
        lines = self.run_check("--summary")
        self.assertEqual(lines[lines.index("Status:"):], [
            "Status:", "Task 1 Export (wip)", "  api#7 open, CI red, changes requested, 1 open threads",
            "    BLOCKER ci-red", "    BLOCKER changes-requested", "  api#8 draft, CI none",
            "Task 2 Page (todo)", "  NUDGE web:ABC-2 no-pr"])


class Schedule(Base):
    def at(self, moment):
        """Sets the clock of check.py."""
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fromisoformat(moment).replace(tzinfo=tz)
        self.patch(check, datetime=Clock)

    def test_a_scheduled_run_stops_outside_the_working_hours(self):
        self.at("2026-12-05T20:00:00")  # a Saturday: the first run still goes
        self.assertIn("USAGE due", self.run_check("--cron"))
        for moment, outside in (("2026-12-05T12:00:00", True), ("2026-12-07T09:59:00", True),
                                ("2026-12-07T10:00:00", False), ("2026-12-07T16:00:00", True)):
            self.at(moment)
            self.assertEqual(self.run_check("--cron") == ["Outside working hours."], outside, moment)
        self.assertNotEqual(self.run_check(), ["Outside working hours."])  # a run by hand goes at any time

    def test_a_quiet_scheduled_run_asks_for_the_usage_once_a_day(self):
        self.at("2026-12-07T10:00:00")
        self.assertIn("USAGE due", self.run_check("--cron"))
        self.assertIn("No change", self.run_check("--cron")[0])  # the session did not write it: no second one
        self.github.set("api#7")
        self.assertEqual(self.run_check("--cron")[-1], "USAGE due")  # a session starts anyway
        self.assertEqual(self.run_check(), ["USAGE due"])
        self.at("2026-12-08T10:00:00")
        self.assertEqual(self.run_check("--cron"), ["USAGE due"])


GH = epic.gh  # the real one, for the test of a failed call

if __name__ == "__main__":
    unittest.main()
