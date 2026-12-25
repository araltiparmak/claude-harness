"""Tests for pr-status.py, against a made-up GitHub and CircleCI."""
import importlib
import io
import json
import sys
import unittest
from unittest import mock

status = importlib.import_module("pr-status")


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

    def test_the_open_threads_show_their_first_and_last_comment(self):
        found = status.threads(pull_request([thread(("ann", "Why\nthis?"), ("me", "Because.")),
                                             thread(("bob", "Typo")), thread(("ann", "Done"), resolved=True)]))
        self.assertEqual(found, ["Open review threads: 2", "  a.py:3  2 comments, last by me", "    first: Why this?",
                                 "    last:  Because.", "  a.py:3  1 comments, last by bob", "    first: Typo"])


if __name__ == "__main__":
    unittest.main()
