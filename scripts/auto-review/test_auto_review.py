"""Tests for auto-review.py, with a made-up GitHub and Claude: no request leaves this computer."""
import contextlib
import copy
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

auto_review = importlib.import_module("auto-review")

DIFF = """\
diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -10,3 +10,3 @@ def f():
 same
--- old comment
+++ new comment
 same\x0c with a form feed
diff --git a/gone.py b/gone.py
--- a/gone.py
+++ /dev/null
@@ -1 +0,0 @@
-x
diff --git a/two.py b/two.py
--- a/two.py
+++ b/two.py
@@ -1,2 +1 @@
 one
-two
@@ -9 +8,2 @@ def g():
-nine
+eight
+nine
\\ No newline at end of file
"""
PR = {"number": 1, "url": "https://github.com/o/r/pull/1", "headRefOid": "new", "state": "OPEN",
      "repository": {"nameWithOwner": "o/r"}, "reviews": {"nodes": [{"commit": {"oid": "old"}}]},
      "reviewRequests": {"nodes": [{"asCodeOwner": True, "requestedReviewer": {"login": "me"}}]}}


def finding(line=11, blocking=True, path="app.py"):
    return {"path": path, "line": line, "blocking": blocking, "comment": "c"}


class Waiting(unittest.TestCase):
    def check(self, expected, **changes):
        self.assertEqual(auto_review.waits_for_me({**copy.deepcopy(PR), **changes}, "me"), expected)

    def request(self, owner, reviewer):
        return {"nodes": [{"asCodeOwner": owner, "requestedReviewer": reviewer}]}

    def test_code_owner(self):
        self.check(True)

    def test_team_of_mine_only(self):
        team = {"members": {"nodes": [{"login": "me"}]}}
        other = {"members": {"nodes": [{"login": "me-too"}]}}
        self.check(True, reviewRequests=self.request(True, team))
        self.check(False, reviewRequests=self.request(True, other))

    def test_left_out(self):
        self.check(False, reviewRequests=self.request(False, {"login": "me"}))
        self.check(False, reviewRequests=self.request(True, {"login": "someone"}))
        self.check(False, reviewRequests=self.request(True, None))
        self.check(False, state="MERGED")
        self.check(False, reviews={"nodes": [{"commit": {"oid": "new"}}]})


class Review(unittest.TestCase):
    def test_commentable_lines(self):
        self.assertEqual(auto_review.commentable(DIFF), {("app.py", 10), ("app.py", 11), ("app.py", 12),
                                                         ("two.py", 1), ("two.py", 8), ("two.py", 9)})

    def build(self, approve, *findings):
        return auto_review.build_review({"summary": "s", "approve": approve, "findings": list(findings)}, DIFF, "new")

    def test_event(self):
        self.assertEqual(self.build(True)["event"], "APPROVE")
        self.assertEqual(self.build(True, finding(blocking=False))["event"], "APPROVE")
        self.assertEqual(self.build(True, finding())["event"], "COMMENT")
        self.assertEqual(self.build(False)["event"], "COMMENT")

    def test_finding_outside_the_diff_goes_to_the_body(self):
        result = self.build(False, finding(), finding(line=99))
        self.assertEqual([c["line"] for c in result["comments"]], [11])
        self.assertIn("app.py:99", result["body"])

    def post(self, now, dry_run=False):
        calls = []

        def run(*cmd, **kwargs):
            calls.append((cmd, kwargs))
            return DIFF
        with mock.patch.multiple(auto_review, run=run, checkout=mock.Mock(), graphql=lambda *a, **k: {"resource": now},
                                 ask_claude=lambda *a: {"summary": "s", "approve": True, "findings": []}), \
                contextlib.redirect_stdout(io.StringIO()):
            outcome = auto_review.review(PR, "me", dry_run)
        return outcome, [json.loads(k["input"]) for c, k in calls if "input" in k]

    def test_posts_on_the_reviewed_commit(self):
        outcome, posted = self.post(PR)
        self.assertEqual(outcome, "approved")
        self.assertEqual((posted[0]["event"], posted[0]["commit_id"]), ("APPROVE", "new"))

    def test_posts_nothing_after_a_new_push_or_in_a_dry_run(self):
        self.assertEqual(self.post({**PR, "headRefOid": "newer"})[1], [])
        self.assertEqual(self.post(PR, dry_run=True)[1], [])

    def test_names_the_model(self):
        for model, name in (("sonnet", "Sonnet"), ("opus", "Opus")):
            with mock.patch.object(auto_review, "MODEL", model):
                self.assertTrue(self.build(True)["body"].endswith(f"_AI review by Claude {name}._"))


class Claude(unittest.TestCase):
    def test_can_only_read_this_pull_request(self):
        run = mock.Mock(return_value='{"structured_output": {"approve": true}}')
        with mock.patch.object(auto_review, "run", run):
            self.assertEqual(auto_review.ask_claude(PR, "folder"), {"approve": True})
        cmd = run.call_args.args
        allowed = cmd[cmd.index("--allowedTools") + 1:cmd.index("--disallowedTools")]
        self.assertEqual(allowed, tuple(f"Bash(gh pr {c} {PR['url']}:*)" for c in ("view", "diff", "checks")))
        self.assertEqual(cmd[cmd.index("--tools") + 1], "Read,Grep,Glob,Bash")

    def test_no_review_is_an_error(self):
        for out in ('{"is_error": true, "structured_output": {"approve": true}}', '{"result": "done"}'):
            with mock.patch.object(auto_review, "run", return_value=out):
                self.assertRaises(RuntimeError, auto_review.ask_claude, PR, "folder")

    def test_run_names_the_timeout_and_reads_any_bytes(self):
        python = auto_review.sys.executable
        with self.assertRaisesRegex(RuntimeError, "took longer than"):
            auto_review.run(python, "-c", "import time; time.sleep(9)", timeout=0.1)
        self.assertEqual(auto_review.run(python, "-c", r"import sys; sys.stdout.buffer.write(b'\xe9')"), "\ufffd")


class Schedule(unittest.TestCase):
    def test_times(self):
        times = auto_review.TIMES
        self.assertEqual((times[0], times[1], times[-1], len(times)), ((9, 30), (9, 45), (16, 0), 27))

    def runs(self, review, times, dry_run=False):
        """How often `review` is called when the job runs `times` times."""
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), mock.patch.multiple(
                auto_review, run=lambda *a, **k: "me", waiting=lambda me: [PR], notify=mock.Mock(), review=review,
                TRIES=Path(folder) / "new" / "tries.json"):
            for _ in range(times):
                auto_review.review_all(dry_run)
            return review.call_count

    def test_does_not_repeat_forever(self):
        self.assertEqual(self.runs(mock.Mock(side_effect=RuntimeError("x")), 6), auto_review.MAX_TRIES)
        self.assertEqual(self.runs(mock.Mock(return_value=auto_review.TOO_LARGE), 6), 1)
        self.assertEqual(self.runs(mock.Mock(side_effect=RuntimeError("x")), 5, dry_run=True), 5)


class Url(unittest.TestCase):
    def test_stops_when_it_is_not_a_pull_request(self):
        for resource in (None, {}):
            with mock.patch.multiple(auto_review, run=lambda *a: "me", graphql=lambda *a, **k: {"resource": resource}):
                with self.assertRaisesRegex(SystemExit, "not a pull request"):
                    auto_review.review_all(dry_run=True, url="https://github.com/o/r")


class Skill(unittest.TestCase):
    def test_stops_without_the_skill(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.object(auto_review.Path, "home", return_value=Path(home)), \
                mock.patch.multiple(auto_review, review_all=mock.Mock(return_value=0), schedule=mock.Mock()):
            for args in ([], ["--dry-run"], ["start"]):
                self.assertRaises(SystemExit, auto_review.main, args)
            auto_review.review_all.assert_not_called()
            auto_review.schedule.assert_not_called()
            skill = Path(home) / ".claude/skills" / auto_review.SKILL
            skill.mkdir(parents=True)
            (skill / "SKILL.md").touch()
            self.assertEqual(auto_review.main([]), 0)


if __name__ == "__main__":
    unittest.main()
