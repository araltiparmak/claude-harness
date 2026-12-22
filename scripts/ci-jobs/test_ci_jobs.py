"""Tests for ci-jobs.py, with a made-up GitHub and CircleCI: no request leaves this computer."""
import contextlib
import importlib
import io
import json
import threading
import unittest
import urllib.error
import urllib.request
from types import SimpleNamespace
from unittest import mock

ci = importlib.import_module("ci-jobs")

CONFIG = {"approval_jobs": ["deploy-dev", "deploy-test"], "jira": {"url": "", "prefixes": []}}
API, WEB = "aaaaaaaa-1111", "bbbbbbbb-2222"  # the ids of the two approvals


class CIJobs(unittest.TestCase):
    def setUp(self):
        self.jobs = {"api": [{"id": API, "name": "deploy-dev", "type": "approval", "status": "on_hold"},
                             {"id": "cccccccc-3333", "name": "unit", "type": "build", "status": "success"}],
                     "web": [{"id": WEB, "name": "deploy-test", "type": "approval", "status": "on_hold"},
                             {"id": "dddddddd-4444", "name": "deploy-prod", "type": "approval", "status": "on_hold"}]}
        self.gh = SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({"data": {"search": {"nodes": [
            {"number": 7, "title": "Export", "url": f"https://example.com/{repo}/7", "headRefName": "feat/x",
             "repository": {"nameWithOwner": f"acme/{repo}"}} for repo in ("web", "api")]}}}))
        self.approved = []
        for name, stand_in in (("circleci", self.circleci), ("config", lambda: CONFIG)):
            patch = mock.patch.object(ci, name, stand_in)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(ci.subprocess, "run", return_value=self.gh)
        patch.start()
        self.addCleanup(patch.stop)
        token = mock.patch.dict(ci.os.environ, {"CIRCLECI_TOKEN": "made-up"})
        token.start()
        self.addCleanup(token.stop)

    def circleci(self, path, method="GET"):
        """The made-up CircleCI: each repo has one pipeline with one workflow, named after the repo."""
        kind, name, *rest = path.split("/")
        if kind == "project":
            repo = rest[1]
            return {"items": [{"id": repo, "number": 5}]}
        if kind == "pipeline":
            return {"items": [{"id": name, "name": "build", "status": "on_hold"}]}
        if method == "POST":
            self.approved.append(rest[1])
        return {"items": self.jobs[name]}

    def run_main(self, *args, answer=None):
        """What a run prints, or the message it stops with. An answer means that a person sits at a terminal."""
        out = io.StringIO()
        stdin = SimpleNamespace(isatty=lambda: answer is not None)
        with contextlib.redirect_stdout(out), mock.patch.object(ci.sys, "stdin", stdin), \
                mock.patch("builtins.input", return_value=answer):
            try:
                ci.main(list(args))
            except SystemExit as stop:
                return out.getvalue() + str(stop)
        return out.getvalue()

    def test_approve_means_the_same_job_after_the_list_changed(self):
        self.jobs["api"][0]["status"] = "success"  # a teammate approved it since the list
        self.assertIn("no approval 'aaaaaaaa'; waiting now: bbbbbbbb", self.run_main("approve", "aaaaaaaa"))
        self.assertIn("no approval '1'; waiting now: bbbbbbbb", self.run_main("approve", "1"))
        self.assertEqual(self.approved, [])
        self.assertEqual(self.run_main("approve", "bbbbbbbb"), "approved acme/web#7 deploy-test\n")
        self.assertEqual(self.approved, [WEB])

    def test_only_a_waiting_job_of_the_config_can_be_approved(self):
        for workflow, job in (("web", "dddddddd-4444"), ("api", "cccccccc-3333"), ("api", WEB),
                              ("../api", API)):
            with self.assertRaises(ValueError):
                ci.approve(workflow, job)
        self.assertEqual(self.approved, [])

    def test_the_dashboard_lists_and_approves_for_its_own_page_only(self):
        server = ci.ThreadingHTTPServer(("127.0.0.1", 0), ci.Dashboard)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        site = f"http://localhost:{server.server_port}"

        def ask(path, body=None, **headers):
            data = None if body is None else json.dumps(body).encode()
            request = urllib.request.Request(site + path, data, {"Content-Type": "application/json", **headers})
            try:
                with urllib.request.urlopen(request, timeout=5) as reply:
                    self.assertEqual(reply.headers["X-Content-Type-Options"], "nosniff")
                    return reply.status, reply.read().decode()
            except urllib.error.HTTPError as refused:
                with refused:
                    return refused.code, refused.read().decode()

        self.assertIn("<title>CI Jobs</title>", ask("/")[1])
        self.assertEqual(json.loads(ask("/api/prs")[1]), {"prs": ci.snapshot(), "jira": CONFIG["jira"]})
        dev = {"workflow": "api", "job": API}
        self.assertEqual(ask("/api/approve", dev, Origin="https://example.com")[0], 403)
        self.assertEqual(ask("/api/approve", dev, Host="example.com")[0], 403)
        self.assertEqual(ask("/api/approve", {"job": API})[0], 400)
        self.assertEqual(self.approved, [])
        self.assertEqual(ask("/api/approve", dev, Origin=site), (200, "{}"))
        self.assertEqual(self.approved, [API])
        self.gh.returncode, self.gh.stderr = 1, "gh auth login\n"
        self.assertEqual(ask("/api/prs"), (502, '{"error": "gh failed: gh auth login"}'))


if __name__ == "__main__":
    unittest.main()
