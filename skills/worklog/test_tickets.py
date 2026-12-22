"""Tests for tickets.py: how sessions and pull requests land in tickets, and the Jira cache."""
import contextlib
import io
import json
import subprocess
import unittest
import urllib.error
from datetime import date

import jira
import page
import store
import tickets
from testkit import ISSUES, Base, pr, quiet, session


class Sorting(Base):
    def test_sub_task_counts_for_its_parent_with_its_own_cost(self):
        data = self.collect([session(1, ["ABC-1"], 2.0), session(2, ["abc-2"], 3.0)])
        (t,) = data["tickets"]
        self.assertEqual((t.key, t.cost, t.own.cost), ("ABC-1", 5.0, 2.0))
        self.assertEqual(t.subs["ABC-2"].cost, 3.0)

    def test_a_story_counts_for_its_epic_with_its_own_cost(self):
        (t,) = self.collect([session(1, ["ABC-9"], 2.0), session(2, ["ABC-5"], 3.0)])["tickets"]
        self.assertEqual((t.key, t.cost, t.own.cost, t.subs["ABC-5"].cost), ("ABC-9", 5.0, 2.0, 3.0))

    def test_a_loop_of_saved_parents_stops(self):
        quiet(store.save, store.PARENTS, {"ABC-3": "ABC-4", "ABC-4": "ABC-3"})
        self.assertEqual(tickets.Jira().top("ABC-3"), "ABC-3")

    def test_a_main_ticket_wins_over_a_sub_task_and_both_over_an_epic(self):
        for keys, picked in ((["ABC-9", "ABC-2"], "ABC-2"), (["ABC-9", "ABC-2", "ABC-3"], "ABC-3")):
            self.assertEqual(tickets.Jira().pick(keys), picked)

    def test_session_takes_the_ticket_of_the_pull_request_from_its_branch(self):
        data = self.collect([session(1, branches=["feature-x"])], opened=[pr(4, "fixes ABC-1", "feature-x")])
        self.assertEqual([(t.key, [p["title"] for p in t.own.prs]) for t in data["tickets"]], [("ABC-1", ["PR 4"])])

    def test_session_takes_the_ticket_of_the_pull_request_holding_its_commits(self):
        row = {**session(1, repo="tools"), "cwd": str(self.tmp), "end": "2026-11-01T10:00:00Z"}
        data = self.collect([row], commits=["Fix label\nfix-label\nCloses ABC-3"])
        self.assertEqual([t.key for t in data["tickets"]], ["ABC-3"])

    def git_repo(self, *steps):
        """A git repo in the test folder, after the git commands given (each a list of arguments)."""
        repo = self.tmp / "repo"
        repo.mkdir()
        for step in [["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "start"], *steps]:
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *step], cwd=repo, check=True,
                           capture_output=True)
        return repo

    def test_an_ignored_key_is_no_ticket(self):
        self.patch(tickets, IGNORE={"ABC-1"})
        data = self.collect([session(1, ["ABC-1"]), session(2, ["abc-1", "ABC-3"]), session(3, title="ABC-1 docs")],
                            opened=[pr(1, "ABC-1 example", "b1")])
        self.assertEqual([t.key for t in data["tickets"]], ["ABC-3"])
        self.assertEqual(len(data["unmapped"]), 2)

    def test_a_mapped_session_counts_for_its_ticket_and_rules_and_reviews_still_win(self):
        rows = [session(1, repo="tools"), session(2, ["ABC-9"]), session(3, repo="tools"),
                session(4, edits=False, review=True)]
        data = self.collect(rows, mapped=["s1", "abc-1", "s2", "ABC-2", "s4", "ABC-3"])
        self.assertEqual(sorted(t.key for t in data["tickets"]), ["ABC-1", "ABC-9"])
        self.assertEqual([r["id"] for r in data["unmapped"]], ["s3"])
        self.assertEqual(data["reviews"].cost, 1.0)
        self.assertEqual({t.key: t.own.mapped for t in data["tickets"]}, {"ABC-1": 1, "ABC-9": 0})
        boxes = page.Page(data).ticket_boxes(data["tickets"], 1, "tickets")
        self.assertIn("1 session mapped by /worklog", "".join(boxes))

    def test_no_session_is_dropped(self):
        rows = [session(1, ["ABC-1"]), session(2, edits=False), session(3, repo="tools")]
        data = self.collect(rows)
        self.assertAlmostEqual(sum(g["cost"] for g in page.Page(data).groups.values()), data["total"])
        self.assertEqual(data["measures"]["cache_hit"], 0.8)

    def test_a_key_jira_does_not_know_leaves_jira_on_for_the_others(self):
        def issue(key):
            if key not in ISSUES:
                raise urllib.error.HTTPError(key, 404, "Not Found", {}, io.BytesIO())
            return ISSUES[key]
        self.patch(jira, issue=issue)
        data = self.collect([session(1, ["ABC-404"]), session(2, ["ABC-1"])])
        self.assertEqual({t.key: t.own.summary for t in data["tickets"]}, {"ABC-404": "", "ABC-1": "Export"})

        def down():
            raise urllib.error.URLError("no route to host")
        self.patch(jira, logged_in=down)
        issues = tickets.Jira()  # a later run: jira.json keeps ABC-404 as unknown, so Jira is not asked again
        self.assertEqual((issues.issue("ABC-404"), issues.down), ({}, False))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual((issues.issue("ABC-405"), issues.down), ({}, True))

    def test_a_refused_login_is_not_taken_for_unknown_keys(self):
        def issue(key):
            raise urllib.error.HTTPError(key, 404, "Not Found", {}, io.BytesIO())  # what Jira says to an anonymous call
        self.patch(jira, issue=issue, logged_in=lambda: False)
        issues = tickets.Jira()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual((issues.issue("ABC-1"), issues.down), ({}, True))
        issues.save()
        self.assertFalse(store.JIRA_CACHE.exists())  # nothing saved as unknown

    def test_a_ticket_without_the_label_shows_by_key_only_and_is_asked_again_the_next_day(self):
        asked = []
        self.patch(jira, issue=lambda key: asked.append(key) or ({"refused": True} if key == "ABC-3" else ISSUES[key]))
        data = self.collect([session(1, ["ABC-3"]), session(2, ["ABC-3"])])
        (t,) = data["tickets"]
        self.assertEqual((t.key, t.own.summary, t.own.type), ("ABC-3", "", ""))
        self.assertEqual(json.loads(store.JIRA_CACHE.read_text())["ABC-3"], {"refused": str(date.today())})
        tickets.Jira().issue("ABC-3")  # the same day: not asked again
        store.JIRA_CACHE.write_text(json.dumps({"ABC-3": {"refused": "2026-01-01"}}))
        tickets.Jira().issue("ABC-3")  # a later day: asked again
        self.assertEqual(asked, ["ABC-3", "ABC-3"])


if __name__ == "__main__":
    unittest.main()
