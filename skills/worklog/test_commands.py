"""Tests for the commands in worklog.py and configure.py: map, note, parent, period, check, setup and prepare."""
import json
import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import configure
import github
import jira
import page
import store
import tickets
import worklog as w
from testkit import Base, pr, quiet, session


class Commands(Base):
    def test_map_refuses_a_key_outside_the_prefixes(self):
        with self.assertRaises(SystemExit):
            w.checked("XYZ-1")

    def test_note_and_parent_save_under_the_key_in_upper_case(self):
        for args in (["note", "abc-1", "Shipped the export."], ["parent", "abc-4", "abc-3", "ABC-3", "abc-3"]):
            self.patch(sys, argv=["worklog.py", *args])
            quiet(w.main)
        self.assertEqual(store.saved(store.NOTES), {"ABC-1": "Shipped the export."})
        self.assertEqual(store.saved(store.PARENTS), {"ABC-4": "ABC-3"})  # a ticket is not its own parent

    def test_check_runs_on_a_fresh_machine(self):
        self.patch(configure, FILE=self.tmp / "none.json", JIRA_PREFIXES=[],
                   CLAUDE_SETTINGS=self.tmp / "settings.json", runs=lambda cmd: False)  # no git, gh or hook set up
        out = quiet(configure.check)
        for part in ("settings", "jira_prefixes", "SessionEnd hook", "ledger", "git user.email", "gh"):
            self.assertIn(f"warn  {part}", out)

    def run_setup(self, answers, claude=None, token="t", issues=("ABC-1", "XYZ-2", "ABC-3"), scoped=False):
        """setup on made-up answers and a made-up Jira; returns the settings file and Claude Code's settings."""
        file, claude_file = self.tmp / "worklog.json", self.tmp / "claude.json"
        if claude is not None:
            claude_file.write_text(json.dumps(claude))
        self.patch(configure, FILE=file, CLAUDE_SETTINGS=claude_file, settings=dict(configure.settings))
        self.patch(configure.subprocess, run=lambda *a, **k: None)  # the check that ends setup
        scoped_url = "https://api.atlassian.com/ex/jira/c1"
        self.patch(configure.jira, search=lambda condition: [{"key": key} for key in issues],
                   scoped_url=lambda site: scoped_url,
                   logged_in=lambda: not scoped or configure.settings.get("jira_api_url") == scoped_url)
        with mock.patch.dict(os.environ):
            os.environ.pop("JIRA_API_TOKEN", None)
            if token:
                os.environ["JIRA_API_TOKEN"] = token
            replies = iter(answers)
            quiet(lambda: configure.setup("/x/worklog.py", ask=lambda q: next(replies), secret=lambda q: ""))
        return json.loads(file.read_text()), (json.loads(claude_file.read_text()) if claude_file.exists() else None)

    def test_setup_finds_the_prefixes_and_adds_the_hook(self):
        mine, claude = self.run_setup(["x.atlassian.net", "me@x.com", "", "", ""], claude={"model": "opus"})
        self.assertEqual(mine, {"jira_url": "https://x.atlassian.net", "jira_email": "me@x.com", "jira_api_url": "",
                                "jira_prefixes": ["ABC", "XYZ"], "dev_dir": configure.settings["dev_dir"]})
        self.assertEqual(claude["model"], "opus")
        self.assertEqual(claude["cleanupPeriodDays"], 90)
        self.assertEqual(claude["hooks"]["SessionEnd"][0]["hooks"][0]["command"], "python3 /x/worklog.py record")
        self.assertTrue(configure.has_hook(claude))

    def test_setup_finds_the_address_a_scoped_token_needs(self):
        mine, _ = self.run_setup(["x.atlassian.net", "me@x.com", "", "", ""], scoped=True)
        self.assertEqual((mine["jira_url"], mine["jira_api_url"], mine["jira_prefixes"]),
                         ("https://x.atlassian.net", "https://api.atlassian.com/ex/jira/c1", ["ABC", "XYZ"]))

    def test_setup_without_jira_or_a_hook_keeps_the_rest(self):
        (self.tmp / "worklog.json").write_text(json.dumps({"exclude_repos": ["side"]}))
        mine, claude = self.run_setup(["", "abc, sup", "~/code", "n"], token="")
        self.assertEqual(mine, {"exclude_repos": ["side"], "jira_prefixes": ["ABC", "SUP"], "dev_dir": "~/code"})
        self.assertIsNone(claude)

    def test_with_hook_leaves_settings_that_have_it(self):
        claude = {"cleanupPeriodDays": 120, "hooks": {"SessionEnd": [
            {"hooks": [{"type": "command", "command": "python3 /a/worklog.py record"}]}]}}
        hook = configure.hook_command("/b/worklog.py")
        self.assertEqual(configure.with_hook(claude, hook), (claude, []))
        self.assertTrue(configure.has_hook(configure.with_hook({}, hook)[0]))
        self.assertEqual(configure.hook_command(str(Path.home() / "my skills" / "worklog.py")),
                         'python3 "$HOME/my skills/worklog.py" record')  # $HOME, and quotes for the space

    def test_period_takes_empty_last_month_or_a_day(self):
        self.assertEqual(w.period("2026-11-01")[0], "2026-11-01")
        first, last = w.period("week")
        self.assertEqual(date.fromisoformat(first).weekday(), 0)
        self.assertEqual(last, str(date.today()))
        for wrong in ("november", "2026-02-30"):
            with self.assertRaises(SystemExit):
                w.period(wrong)


class Prepare(Base):
    def test_prepare_offers_assigned_and_in_progress_issues_and_notes_show(self):
        other = {"summary": "Another team's issue", "type": "Bug"}  # outside jira_prefixes, so map would refuse it
        updated, in_progress = jira.updated, jira.in_progress
        self.patch(jira, updated=lambda since, until: {**updated(since, until), "XYZ-7": other},
                   in_progress=lambda day: {**in_progress(day), "XYZ-8": other})
        data = self.collect([session(1, ["ABC-1"], 2.0), session(2, repo="tools")])
        found = json.loads(quiet(w.prepare, ["2026-11-01"]))
        self.assertEqual(sorted(found["assigned"]), ["ABC-2", "ABC-3", "ABC-4", "ABC-5", "ABC-9"])
        self.assertEqual([s["id"] for s in found["sessions"]], ["s2"])
        self.assertEqual(found["in_progress"], {"2026-11-02": {"ABC-3": "Typo"}})
        data["notes"] = {"ABC-1": "Shipped the export."}
        self.assertIn("Shipped the export.", page.Page(data).ticket_boxes(data["tickets"], 1, "tickets")[0])

    def test_a_skipped_session_is_offered_again_only_with_all(self):
        self.collect([session(2, repo="tools"), session(3, repo="tools")], mapped=["s2", "-"])
        self.assertEqual([s["id"] for s in json.loads(quiet(w.prepare, ["2026-11-01"]))["sessions"]], ["s3"])
        self.assertEqual([s["id"] for s in json.loads(quiet(w.prepare, ["2026-11-01", "--all"]))["sessions"]],
                         ["s2", "s3"])
        self.assertEqual(w.collect("2026-11-01", "2026-11-30")["tickets"], [])  # - names no ticket

    def test_with_every_session_decided_on_and_no_note_due_prepare_writes_the_report(self):
        long_id = "0a1b2c3d-1111-2222-3333-444455556666"
        self.collect([session(1, ["ABC-1"], 2.0), {**session(2, repo="tools"), "id": long_id}, session(3, repo="tools")])
        offered = [s["id"] for s in json.loads(quiet(w.prepare, ["2026-11-01"]))["sessions"]]
        self.assertEqual(offered, ["0a1b2c3d", "s3"])  # map takes the start of an id
        self.patch(sys, argv=["worklog.py", "map", offered[0], "-", "s3", "abc-1"])
        quiet(w.main)
        self.assertEqual(store.saved(store.MAPPED), {long_id: "-", "s3": "ABC-1"})
        self.assertIn(f"Page: {self.tmp / 'report.html'}", quiet(w.prepare, ["2026-11-01"]))
        with self.assertRaisesRegex(SystemExit, "0 sessions start with zz"):
            w.session_id("zz")

    def test_with_no_ticket_to_map_a_session_to_prepare_writes_the_report(self):
        self.patch(jira, updated=lambda since, until: {}, in_progress=lambda day: {})
        self.collect([session(1, repo="tools"), session(2, repo="tools")])
        self.assertIn("report.html", quiet(w.prepare, ["2026-11-01"]))

    def test_titles_for_a_note_come_once_until_they_change(self):
        unplaced = session(4, repo="tools")  # without a session to map, prepare would write the report
        self.collect([session(1, ["ABC-1"], 6.0), session(3, ["ABC-3"], 1.0), unplaced])
        quiet(store.save, store.NOTES, {"ABC-1": "Shipped the export."})

        def ticket(key):
            return next(t for t in json.loads(quiet(w.prepare, ["2026-11-01"]))["tickets"] if t["key"] == key)
        self.assertEqual(ticket("ABC-1")["sessions"], ["Session 1"])  # the first time: titles and the note
        self.assertEqual(ticket("ABC-1"), {"key": "ABC-1", "summary": "Export", "cost": 6.0})
        self.assertEqual(ticket("ABC-3"), {"key": "ABC-3", "summary": "Typo", "cost": 1.0})  # under NOTE_FROM
        self.collect([session(1, ["ABC-1"], 6.0), session(2, ["ABC-1"], 1.0), unplaced])
        self.assertEqual(ticket("ABC-1")["sessions"], ["Session 1", "Session 2"])

    def test_a_past_days_in_progress_issues_are_asked_once(self):
        asked = []
        in_progress = jira.in_progress
        self.patch(jira, in_progress=lambda day: asked.append(day) or in_progress(day))
        self.collect([session(2, repo="tools")])
        for _ in range(2):
            self.assertEqual(json.loads(quiet(w.prepare, ["2026-11-01"]))["in_progress"],
                             {"2026-11-02": {"ABC-3": "Typo"}})
        self.assertEqual(asked, ["2026-11-02"])

    def test_report_reuses_the_pull_requests_prepare_fetched(self):
        calls = []
        self.patch(github, pull_requests=lambda since, until: calls.append(since) or {"opened": [pr(1, "x", "b")]})
        self.assertEqual(tickets.pull_requests("2026-11-01", "2026-11-30"), {"opened": [pr(1, "x", "b")]})
        self.assertEqual(tickets.pull_requests("2026-11-01", "2026-11-30", reuse=True), {"opened": [pr(1, "x", "b")]})
        tickets.pull_requests("2026-10-01", "2026-11-30", reuse=True)  # another period: asked again
        self.assertEqual(calls, ["2026-11-01", "2026-10-01"])


if __name__ == "__main__":
    unittest.main()
