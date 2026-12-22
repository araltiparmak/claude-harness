"""Tests for github.py."""
import json
import re
import unittest

import github
from testkit import Base


class GitHub(Base):
    def test_github_splits_your_pull_requests_into_opened_and_earlier(self):
        def node(n, created, reviews=()):
            return {"title": f"PR {n}", "url": f"https://github.com/acme/api/pull/{n}", "state": "MERGED",
                    "isDraft": False, "createdAt": created, "headRefName": f"b{n}", "body": "", "author": {"login": "me"},
                    "repository": {"name": "api"}, "commits": {"nodes": []},
                    "reviews": {"nodes": [{"author": {"login": "me"}, "submittedAt": t} for t in reviews]}}
        self.clock("Europe/Berlin")  # UTC+1 in November
        mine = [node(1, "2026-10-20T09:00:00Z"), node(2, "2026-10-31T23:30:00Z"), node(3, "2026-11-30T23:30:00Z")]
        theirs = [node(4, "2026-11-02T09:00:00Z", ["2026-11-03T09:00:00Z", None])]  # None: a review still pending
        self.patch(github, search=lambda q: ("me", theirs if "reviewed-by" in q else mine))
        found = github.pull_requests("2026-11-01", "2026-11-30")
        self.assertEqual({kind: [(p["title"], p["date"]) for p in prs] for kind, prs in found.items()},
                         {"opened": [("PR 2", "2026-11-01")], "earlier": [("PR 1", "2026-10-20")],
                          "reviewed": [("PR 4", "2026-11-03")]})

    def test_one_gh_request_per_session_for_the_commits_not_cached(self):
        asked = []

        def output(cmd, cwd=None):
            if cmd[0] == "git":
                return {"remote": "git@github.com:acme/api.git", "config": "me@acme.com"}.get(cmd[1], "aaa\nbbb")
            asked.append(re.findall(r'oid: "(\w+)"', cmd[4]))
            return json.dumps({"data": {"repository": {
                "c0": {"associatedPullRequests": {"nodes": [{"title": "Export", "headRefName": "ABC-1", "body": None}]}},
                "c1": None}}})  # c1: a commit GitHub does not have, never pushed
        self.patch(github, output=output)
        for _ in range(2):
            self.assertEqual(github.commit_pulls(str(self.tmp), "2026-11-01T09:00:00Z", "2026-11-01T10:00:00Z"),
                             ["Export\nABC-1\n"])
        self.assertEqual(asked, [["aaa", "bbb"], ["bbb"]])  # aaa came from commits.json the second time


if __name__ == "__main__":
    unittest.main()
