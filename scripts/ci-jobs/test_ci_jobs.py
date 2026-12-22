"""Tests for ci-jobs.py, with a made-up GitHub and CircleCI: no request leaves this computer."""
import contextlib
import importlib
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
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
        patch = mock.patch.object(ci.subprocess, "run", lambda *args, **kwargs: self.gh)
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
            if isinstance(self.jobs[repo], OSError):
                raise self.jobs[repo]
            return {"items": [{"id": repo, "number": 5}] if self.jobs[repo] else []}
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
                mock.patch("builtins.input", lambda _: answer):
            try:
                ci.main(list(args))
            except SystemExit as stop:
                return out.getvalue() + str(stop)
        return out.getvalue()

    def test_the_list_gives_a_waiting_approval_a_number_and_an_id(self):
        self.assertEqual(self.run_main().splitlines(), [
            "acme/api#7  Export", "      build  [on_hold]",
            f"    1   {'deploy-dev':<32} on_hold  aaaaaaaa", f"        {'unit':<32} success", "",
            "acme/web#7  Export", "      build  [on_hold]",
            f"    2   {'deploy-test':<32} on_hold  bbbbbbbb", f"        {'deploy-prod':<32} on_hold", ""])

    def test_approve_means_the_same_job_after_the_list_changed(self):
        self.jobs["api"][0]["status"] = "success"  # a teammate approved it since the list
        self.assertIn("no approval 'aaaaaaaa'; waiting now: bbbbbbbb", self.run_main("approve", "aaaaaaaa"))
        self.assertIn("no approval '1'; waiting now: bbbbbbbb", self.run_main("approve", "1"))
        self.assertEqual(self.approved, [])
        self.assertEqual(self.run_main("approve", "bbbbbbbb"), "approved acme/web#7 deploy-test\n")
        self.assertEqual(self.approved, [WEB])

    def test_approve_takes_several_ids_or_all(self):
        self.run_main("approve", "bbbbbbbb,", "aaaaaaaa")
        self.run_main("approve", "all")
        self.assertEqual(self.approved, [API, WEB] * 2)
        self.assertIn("waiting now: aaaaaaaa, bbbbbbbb", self.run_main("approve"))

    def test_a_refused_approval_stops_the_ones_after_it(self):
        with mock.patch.object(ci, "approve", side_effect=OSError("HTTP Error 403")) as approve:
            self.assertEqual(self.run_main("approve", "all"), "stopped at acme/api#7 deploy-dev: HTTP Error 403")
        approve.assert_called_once_with("api", API)

    def test_the_prompt_takes_the_numbers_of_its_list(self):
        self.run_main(answer="2")
        self.assertEqual(self.approved, [WEB])
        self.assertIn("no approval 'y'; waiting now: 1, 2", self.run_main(answer="y"))
        self.run_main(answer="")
        self.assertEqual(self.approved, [WEB])

    def test_only_a_waiting_job_of_the_config_can_be_approved(self):
        for workflow, job in (("web", "dddddddd-4444"), ("api", "cccccccc-3333"), ("api", WEB)):
            with self.assertRaises(ValueError):
                ci.approve(workflow, job)
        self.assertEqual(self.approved, [])

    def test_a_pr_without_its_jobs_shows_why_and_the_others_load(self):
        not_found = urllib.error.HTTPError("", 404, "Not Found", None, io.BytesIO())
        self.addCleanup(not_found.close)
        for jobs, why in ((not_found, "not a CircleCI project (gh/ slug)"), ([], "no pipeline for this branch"),
                          (TimeoutError("timed out"), "CircleCI not reachable: timed out")):
            self.jobs["api"] = jobs
            self.assertIn(f"acme/api#7  Export\n      {why}\n\nacme/web#7  Export\n      build", self.run_main())

    def test_a_failing_gh_stops_with_its_own_message(self):
        self.gh = SimpleNamespace(returncode=1, stderr="gh auth login\n", stdout="")
        self.assertEqual(self.run_main(), "gh failed: gh auth login")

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
        self.gh = SimpleNamespace(returncode=1, stderr="gh auth login\n", stdout="")
        self.assertEqual(ask("/api/prs"), (502, '{"error": "gh failed: gh auth login"}'))


class Config(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "ci-jobs.json"
            if text is not None:
                file.write_text(text)
            with mock.patch.object(ci, "CONFIG", file):
                return ci.config.__wrapped__()

    def test_the_example_is_valid(self):
        example = Path(ci.__file__).with_name("ci-jobs.example.json").read_text()
        self.assertEqual(self.read(example), json.loads(example))
        self.assertEqual(self.read('{"approval_jobs": []}'), {"approval_jobs": [],
                                                              "jira": {"url": "", "prefixes": []}})

    def test_a_missing_or_wrong_config_says_what_to_do(self):
        for text, message in ((None, "no config at"), ("{", "is not valid JSON"),
                              ('{"approval_jobs": "deploy-dev"}', "must be a list of job names")):
            with self.assertRaisesRegex(SystemExit, message):
                self.read(text)


if __name__ == "__main__":
    unittest.main()
