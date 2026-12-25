"""Tests for dispatch.py, with a stand-in for the claude command that records its calls."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dispatch
import epic

CONFIG = {"tickets": ["ABC-1", "ABC-2"], "tasks": {"1": {"name": "Refund API", "repos": ["api", "web"]},
                                                   "2": {"name": "Emails", "repos": ["mail"]}}}
CLAUDE = """#!/usr/bin/env python3
import json, os, sys
home = os.environ["FAKE"]
if sys.argv[1] == "agents":
    print(open(home + "/agents.json").read())
elif os.path.exists(home + "/untrusted"):
    sys.exit("Workspace not trusted.")
else:
    open(home + "/calls", "a").write(json.dumps([os.path.basename(os.getcwd()), *sys.argv[1:]]) + "\\n")
"""


class Dispatch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        for name in ("bin", "epics/shop", "dev/api", "dev/web", "dev/mail"):
            (self.home / name).mkdir(parents=True)
        (self.home / "bin/claude").write_text(CLAUDE)
        (self.home / "bin/claude").chmod(0o755)
        self.config(CONFIG)
        self.agents()
        env = {"FAKE": str(self.home), "PATH": f"{self.home}/bin{os.pathsep}{os.environ['PATH']}"}
        for patcher in (mock.patch.dict(os.environ, env), mock.patch.object(epic, "EPICS", self.home / "epics"),
                        mock.patch.object(dispatch, "EPICS", self.home / "epics"),
                        mock.patch.object(dispatch, "DEV", self.home / "dev")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def config(self, cfg):
        (self.home / "epics/shop/epic.json").write_text(json.dumps(cfg))

    def agents(self, **states):
        rows = [{"kind": "background", "name": name.replace("_", "-"), "state": s} for name, s in states.items()]
        rows += [{"kind": "interactive", "name": "shop-task-2-mail"}, {"kind": "background", "state": "working"}]
        (self.home / "agents.json").write_text(json.dumps(rows))

    def run_it(self, *args):
        """(exit code, output lines, the claude calls that started a session)"""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = dispatch.main(["shop", *args])
        calls = self.home / "calls"
        return code, out.getvalue().splitlines(), [json.loads(c) for c in calls.read_text().splitlines()] \
            if calls.exists() else []

    def test_each_repo_of_a_task_gets_a_session_in_its_folder(self):
        code, lines, calls = self.run_it("1")
        self.assertEqual((code, lines), (0, ["STARTED shop-task-1-api", "STARTED shop-task-1-web"]))
        self.assertEqual([call[:4] for call in calls], [["api", "--bg", "--name", "shop-task-1-api"],
                                                        ["web", "--bg", "--name", "shop-task-1-web"]])
        self.assertIn("Do task 1 (Refund API) of the epic shop", calls[0][4])
        self.assertIn("ABC-1, ABC-2", calls[0][4])

    def test_an_open_session_is_not_started_twice_and_a_finished_one_is(self):
        self.agents(shop_task_1_api="blocked", shop_task_1_web="done")
        _, lines, calls = self.run_it("1")
        self.assertEqual(lines, ["OPEN shop-task-1-api (blocked)", "STARTED shop-task-1-web"])
        self.assertEqual(len(calls), 1)

    def test_the_limit_counts_the_open_sessions_of_this_epic_only(self):
        self.config({**CONFIG, "parallel": 2})
        self.agents(shop_task_1_api="working", shop2_task_1_api="working", shop_task_9_old="done")
        code, lines, calls = self.run_it("1", "2")
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["OPEN shop-task-1-api (working)", "STARTED shop-task-1-web",
                                 "NOT STARTED shop-task-2-mail: 2 sessions are open, and the limit is 2"])
        self.assertEqual(len(calls), 1)

    def test_a_refusal_of_claude_and_a_missing_folder_are_shown(self):
        (self.home / "untrusted").touch()
        (self.home / "dev/web").rmdir()
        code, lines, _ = self.run_it("1")
        self.assertEqual((code, lines), (1, ["NOT STARTED shop-task-1-api: Workspace not trusted.",
                                             f"NOT STARTED shop-task-1-web: no folder {self.home}/dev/web"]))

    def test_the_list_the_dry_run_and_an_unknown_task_start_nothing(self):
        self.agents(shop_task_1_api="working")
        self.assertEqual(self.run_it()[1], ["Task 1 Refund API", "  api: working", "  web: no session",
                                            "Task 2 Emails", "  mail: no session"])
        self.assertEqual(self.run_it("2", "--dry-run")[1:], (["WOULD START shop-task-2-mail"], []))
        with self.assertRaises(SystemExit):
            self.run_it("7")
        self.assertFalse((self.home / "calls").exists())

    def test_a_name_that_is_a_path_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "Not an epic name"):
            dispatch.main(["../shop", "1"])


if __name__ == "__main__":
    unittest.main()
