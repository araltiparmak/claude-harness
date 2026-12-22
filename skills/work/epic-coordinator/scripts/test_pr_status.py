"""Tests for pr-status.py, against a made-up GitHub and CircleCI."""
import contextlib
import importlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

status = importlib.import_module("pr-status")
ACTIONS = "https://github.com/acme/api/actions/runs/5/job/"
CIRCLE = "https://app.circleci.com/pipelines/github/acme/api/9/workflow/aa-1/job/bb-2"


def check(name, state, bucket, link=""):
    return {"name": name, "state": state, "bucket": bucket, "link": link}


def pull_request(threads=(), checks=True):
    return {"commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": "FAILURE"} if checks else None}}]},
            "reviewThreads": {"nodes": list(threads)}}


def thread(*comments, resolved=False):
    nodes = [{"author": {"login": by}, "bodyText": text} for by, text in comments]
    return {"isResolved": resolved, "path": "a.py", "line": 3, "first": {"totalCount": len(nodes), "nodes": nodes[:1]},
            "last": {"nodes": nodes[-1:]}}


class Status(unittest.TestCase):
    def ci(self, *checks, logs=None, token=""):
        """The CI lines of a PR with these checks. logs maps a job id to its log."""
        def gh(*args):
            if args[:2] == ("pr", "checks"):
                return json.dumps(checks)
            job = args[args.index("--job") + 1]
            return logs[job] if job in (logs or {}) else sys.exit(f"gh run view failed: HTTP 410 for {job}")
        with mock.patch.object(status, "gh", gh), mock.patch.dict(status.os.environ, CIRCLECI_TOKEN=token):
            return status.ci(pull_request(), "acme/api", "7")

    def test_every_failed_check_is_listed_whatever_its_link(self):
        lines = self.ci(check("Sonar", "FAILURE", "fail", "https://sonarcloud.io/x"),
                        check("e2e", "CANCELLED", "cancel"), check("lint", "SUCCESS", "pass"),
                        check("deploy", "QUEUED", "pending"), check("docs", "SKIPPED", "skipping"))
        self.assertEqual(lines, ["CI: 2 failed, 1 pending, 2 other", "  FAILURE Sonar  https://sonarcloud.io/x",
                                 "  CANCELLED e2e  "])

    def test_two_failed_jobs_of_one_run_show_their_own_logs(self):
        lines = self.ci(check("a", "FAILURE", "fail", ACTIONS + "11"), check("b", "FAILURE", "fail", ACTIONS + "12"),
                        logs={"11": "start\nerror: a broke\n\nend", "12": "one\ntwo\n"})
        self.assertEqual(lines[1:], [f"  FAILURE a  {ACTIONS}11", "    error: a broke",
                                     f"  FAILURE b  {ACTIONS}12", "    one", "    two"])

    def test_a_log_that_is_gone_leaves_the_link(self):
        lines = self.ci(check("a", "FAILURE", "fail", ACTIONS + "11"), check("b", "FAILURE", "fail"))
        self.assertEqual(lines[2:], ["    (no log: SystemExit('gh run view failed: HTTP 410 for 11'))",
                                     "  FAILURE b  "])

    def test_a_circleci_job_shows_its_failed_steps_when_there_is_a_token(self):
        answers = {
            "https://circleci.com/api/v2/workflow/aa-1/job": {"items": [
                {"id": "bb-1"}, {"id": "bb-2", "project_slug": "github/acme/api", "job_number": 4}]},
            "https://circleci.com/api/v1.1/project/gh/acme/api/4": {"steps": [
                {"name": "Install", "actions": [{"failed": None, "output_url": "https://out/1"}]},
                {"name": "Test", "actions": [{"failed": True, "output_url": "https://out/2"}]}]},
            "https://out/2": [{"message": "12 passed\n1 fai"}, {"message": "led\n"}]}
        failed = check("test", "FAILURE", "fail", CIRCLE)
        with mock.patch.object(status, "circleci", answers.__getitem__):
            self.assertEqual(self.ci(failed, token="secret")[2:], ["    step: Test", "    1 failed"])
            self.assertEqual(self.ci(failed)[2:], [])

    def test_a_pr_without_checks_is_not_asked_for_them(self):
        with mock.patch.object(status, "gh", side_effect=AssertionError("gh fails on such a PR")):
            self.assertEqual(status.ci(pull_request(checks=False), "acme/api", "7"),
                             ["CI: 0 failed, 0 pending, 0 other"])

    def test_the_open_threads_show_their_first_and_last_comment(self):
        found = status.threads(pull_request([thread(("ann", "Why\nthis?"), ("me", "Because.")),
                                             thread(("bob", "Typo")), thread(("ann", "Done"), resolved=True)]))
        self.assertEqual(found, ["Open review threads: 2", "  a.py:3  2 comments, last by me", "    first: Why this?",
                                 "    last:  Because.", "  a.py:3  1 comments, last by bob", "    first: Typo"])

    def test_only_the_first_sonar_findings_are_shown(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name)
        script, repo = home / "sonar.sh", home / "dev" / "api"
        script.write_text('echo "PR $1 in ${PWD##*/}"; seq 17\n')
        with mock.patch.object(status, "SONAR", script), mock.patch.object(status.Path, "home", lambda: home):
            self.assertEqual(status.sonar("api", "7"), [])  # the repo is not on this computer
            repo.mkdir(parents=True)
            lines = status.sonar("api", "7")
        self.assertEqual(lines, ["Sonar:", "  PR 7 in api", *(f"  {n}" for n in range(1, 15)),
                                 f"  ... 3 more: run sonar.sh 7 in {repo}"])

    def test_the_command_needs_the_owner(self):
        out = io.StringIO()
        with mock.patch.multiple(status, pull_request=lambda *args: pull_request(checks=False),
                                 sonar=lambda repo, number: ["Sonar:"]), contextlib.redirect_stdout(out):
            status.main(["api", "7", "--owner", "acme"])
            for wrong in ([], ["api", "7"], ["api", "7", "acme", "--owner"]):
                with self.assertRaises(SystemExit):
                    status.main(wrong)
        self.assertEqual(out.getvalue().splitlines(), ["acme/api#7", "CI: 0 failed, 0 pending, 0 other",
                                                       "Open review threads: 0", "Sonar:"])


if __name__ == "__main__":
    unittest.main()
