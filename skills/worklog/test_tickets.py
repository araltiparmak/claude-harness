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

    def test_a_saved_parent_puts_the_child_in_the_parent_box(self):
        quiet(store.save, store.PARENTS, {"ABC-4": "ABC-3"})
        (t,) = self.collect([session(1, ["ABC-3"]), session(2, ["ABC-4"])])["tickets"]
        self.assertEqual((t.key, list(t.subs)), ("ABC-3", ["ABC-4"]))

    def test_a_loop_of_saved_parents_stops(self):
        quiet(store.save, store.PARENTS, {"ABC-3": "ABC-4", "ABC-4": "ABC-3"})
        self.assertEqual(tickets.Jira().top("ABC-3"), "ABC-3")

    def test_a_main_ticket_wins_over_a_sub_task_and_both_over_an_epic(self):
        for keys, picked in ((["ABC-9", "ABC-2"], "ABC-2"), (["ABC-9", "ABC-2", "ABC-3"], "ABC-3")):
            self.assertEqual(tickets.Jira().pick(keys), picked)

    def test_session_takes_the_ticket_of_the_pull_request_from_its_branch(self):
        data = self.collect([session(1, branches=["feature-x"])], opened=[pr(4, "fixes ABC-1", "feature-x")])
        self.assertEqual([(t.key, [p["title"] for p in t.own.prs]) for t in data["tickets"]], [("ABC-1", ["PR 4"])])

    def test_a_branch_of_an_earlier_pull_request_still_names_its_ticket(self):
        data = self.collect([session(1, branches=["feature-y"])], earlier=[pr(3, "ABC-4 label", "feature-y")])
        (t,) = data["tickets"]
        self.assertEqual((t.key, t.own.prs), ("ABC-4", []))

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

    def test_a_branch_that_got_its_key_later_still_finds_its_pull_request(self):
        repo = self.git_repo(["checkout", "-q", "-b", "mock"], ["checkout", "-q", "-b", "feat/ABC-1-export"],
                             ["checkout", "-q", "-b", "side"], ["branch", "-m", "side", "fix-label"])
        rows = [{**session(1, branches=["mock"]), "cwd": str(repo)}, {**session(2, branches=["side"]), "cwd": str(repo)},
                {**session(3), "cwd": str(repo)}]
        data = self.collect(rows, opened=[pr(4, "ABC-1 export", "feat/ABC-1-export"), pr(5, "ABC-4", "fix-label")])
        self.assertEqual([(t.key, t.own.titles) for t in data["tickets"]],
                         [("ABC-1", ["Session 1"]), ("ABC-4", ["Session 2"])])
        self.assertEqual([r["id"] for r in data["unmapped"]], ["s3"])  # main leads to every branch

    def test_a_key_in_the_session_title_counts(self):
        (t,) = self.collect([{**session(1), "title": "ABC-3 typo on the page"}])["tickets"]
        self.assertEqual(t.key, "ABC-3")

    def test_an_ignored_key_is_no_ticket(self):
        self.patch(tickets, IGNORE={"ABC-1"})
        data = self.collect([session(1, ["ABC-1"]), session(2, ["abc-1", "ABC-3"]), session(3, title="ABC-1 docs")],
                            opened=[pr(1, "ABC-1 example", "b1")])
        self.assertEqual([t.key for t in data["tickets"]], ["ABC-3"])
        self.assertEqual(len(data["unmapped"]), 2)

    def test_a_pr_review_session_recorded_before_counts_as_a_review(self):
        row = session(1, edits=False, cost=2.0, used={"command": {"pr-review": 1}})
        data = self.collect([row], reviewed=[pr(7, "", "b", author="teammate")])
        self.assertEqual((data["reviews"].cost, data["unmapped"]), (2.0, []))

    def test_tooling_repos_get_their_own_group_and_a_key_still_wins(self):
        self.patch(tickets, TOOLING_REPOS=["tools"])
        data = self.collect([session(1, repo="tools"), session(2, ["ABC-1"], repo="tools"), session(3)])
        self.assertEqual((list(data["tooling"]), data["tooling"]["tools"].cost, list(data["other"])),
                         (["tools"], 1.0, ["api"]))
        self.assertEqual([r["id"] for r in data["unmapped"]], ["s3"])  # prepare offers no tooling session
        self.assertEqual(page.Page(data).groups["tooling"]["cost"], 1.0)

    def test_review_sessions_add_up_to_one_total(self):
        rows = [session(1, edits=False, review=True, cost=1.5), session(2, edits=False, review=True, cost=0.5)]
        data = self.collect(rows, reviewed=[pr(7, "", "b", author="teammate")])
        self.assertEqual((data["reviews"].cost, page.Page(data).groups["reviews"]["cost"]), (2.0, 2.0))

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

    def test_a_small_ticket_without_a_summary_shows_its_note_alone(self):
        self.patch(jira, issue=lambda key: {"refused": True})
        data = self.collect([session(3, ["ABC-3"], 1.0)])
        data["notes"] = {"ABC-3": "Fixed the typo."}
        box = page.Page(data).ticket_boxes(data["tickets"], 1, "tickets")[0]
        self.assertIn("<small>Fixed the typo.", box)

    def test_a_key_jira_did_not_know_is_asked_again_after_unknown_days(self):
        old = str(date.today().replace(year=date.today().year - 1))
        store.JIRA_CACHE.write_text(json.dumps({"ABC-1": {"unknown": old}, "ABC-3": {"unknown": str(date.today())}}))
        issues = tickets.Jira()
        self.assertEqual((issues.issue("ABC-1")["summary"], issues.issue("ABC-3")), ("Export", {}))

    def test_a_session_counts_for_its_day_on_this_computers_clock(self):
        self.clock("Europe/Berlin")  # UTC+1 in November
        rows = [{**session(1), "start": "2026-10-31T23:30:00Z"}, {**session(2), "start": "2026-11-30T23:30:00Z"}]
        data = self.collect(rows)
        self.assertEqual([(r["id"], r["day"]) for r in data["unmapped"]], [("s1", "2026-11-01")])

    def test_a_sub_task_alone_opens_the_box_of_its_parent(self):
        (t,) = self.collect([session(1, ["ABC-2"])])["tickets"]
        self.assertEqual((t.key, t.own.cost, list(t.subs), list(t.repos)), ("ABC-1", 0, ["ABC-2"], ["api"]))


if __name__ == "__main__":
    unittest.main()
