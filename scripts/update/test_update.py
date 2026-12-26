"""Runs update.sh against a throwaway home: the profile question, the saved answer and the skipped skills."""

import json
import os
import pty
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


class Profile(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.repo = self.tmp / "dev" / "claude-harness"
        for part in ("claude", "scripts/update", "skills"):
            shutil.copytree(REPO / part, self.repo / part)
        # Folders without git: the pull fails with a warning, and nothing goes to the network.
        for name in ("diagram", "trailer", "worklog"):
            (self.tmp / "dev" / name).mkdir()

    def update(self, *args, typed=None, **env):
        """Runs update.sh; typed is what the person enters at a terminal, None means no terminal."""
        clean = {k: v for k, v in os.environ.items() if k not in ("HARNESS_PROFILE", "SKIP_SKILLS")}
        command = ["bash", str(self.repo / "scripts/update/update.sh"), *args]
        options = {"env": {**clean, "HOME": str(self.home), **env}, "capture_output": True, "text": True, "timeout": 60}
        if typed is None:
            return subprocess.run(command, stdin=subprocess.DEVNULL, **options)
        ours, theirs = pty.openpty()
        try:
            os.write(ours, typed.encode())
            return subprocess.run(command, stdin=theirs, **options)
        finally:
            os.close(ours)
            os.close(theirs)

    def settings(self):
        return json.loads((self.home / ".claude/settings.json").read_text())

    def has(self, skill):
        return (self.home / ".claude/skills" / skill).is_symlink()

    def test_asks_once_and_work_leaves_skills_out(self):
        first = self.update(typed="office\nwork\n")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stderr.count("Which profile"), 2)
        self.assertEqual(self.settings()["env"]["HARNESS_PROFILE"], "work")
        self.assertIn("autoCompactWindow", self.settings())
        self.assertFalse(self.has("react-app") or self.has("mobile-app"))
        self.assertTrue(self.has("todo"))
        again = self.update(typed="")
        self.assertNotIn("Which profile", again.stderr)
        self.assertEqual(self.settings()["env"]["HARNESS_PROFILE"], "work")

    def test_argument_changes_the_saved_profile(self):
        self.update("work")
        self.update("home")
        self.assertEqual(self.settings()["env"]["HARNESS_PROFILE"], "home")
        self.assertNotIn("autoCompactWindow", self.settings())
        self.assertTrue(self.has("react-app") and self.has("mobile-app"))

    def test_unknown_argument_changes_nothing(self):
        self.assertEqual(self.update("office").returncode, 1)
        self.assertFalse((self.home / ".claude").exists())

    def test_old_variable_is_the_answer_until_one_is_saved(self):
        self.update(HARNESS_PROFILE="home")
        self.update(HARNESS_PROFILE="work")
        self.assertEqual(self.settings()["env"]["HARNESS_PROFILE"], "home")

    def test_without_a_terminal_it_installs_without_a_profile(self):
        run = self.update()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("no profile chosen", run.stderr)
        self.assertNotIn("env", self.settings())
        self.assertFalse((self.home / ".claude/.harness/profile").exists())


if __name__ == "__main__":
    unittest.main()
