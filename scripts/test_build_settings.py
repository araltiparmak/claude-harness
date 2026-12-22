"""Tests of build-settings.py, run as update.sh runs it: python3 -m unittest test_build_settings"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("build-settings.py")


class BuildSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.base, self.overlay = self.dir / "base.json", self.dir / "overlay.json"
        self.target, self.state = self.dir / "settings.json", self.dir / ".harness" / "settings.last.json"

    def run_script(self, force=False):
        env = {k: v for k, v in os.environ.items() if k != "HARNESS_FORCE"}
        if force:
            env["HARNESS_FORCE"] = "1"
        args = [sys.executable, str(SCRIPT), self.base, self.overlay, self.target, self.state]
        return subprocess.run(args, capture_output=True, text=True, env=env)

    def write(self, path, data):
        path.write_text(json.dumps(data))

    def read(self, path):
        return json.loads(path.read_text())

    def install(self, base):
        """A first run that writes base, as on a fresh machine."""
        self.write(self.base, base)
        self.assertEqual(self.run_script().returncode, 0)

    def test_objects_merge_key_by_key_lists_concatenate_and_the_overlay_wins_otherwise(self):
        self.write(self.base, {"env": {"A": "1", "B": "2"}, "allow": ["x", "y"], "theme": "dark", "keep": True})
        self.write(self.overlay, {"env": {"B": "3", "C": "4"}, "allow": ["y", "z"], "theme": "light"})
        result = self.run_script()
        self.assertEqual((result.returncode, result.stdout), (0, "wrote settings.json\n"))
        wanted = {"env": {"A": "1", "B": "3", "C": "4"}, "allow": ["x", "y", "z"], "theme": "light", "keep": True}
        self.assertEqual(self.read(self.target), wanted)
        self.assertEqual(self.read(self.state), wanted)

    def test_a_missing_overlay_counts_as_empty(self):
        self.install({"theme": "dark"})
        self.assertEqual(self.read(self.target), {"theme": "dark"})

    def test_a_second_run_finds_the_file_current(self):
        self.install({"theme": "dark"})
        result = self.run_script()
        self.assertEqual((result.returncode, result.stdout), (0, "settings.json is current\n"))

    def test_a_change_made_outside_is_shown_and_kept(self):
        self.install({"theme": "dark"})
        self.write(self.target, {"theme": "dark", "plugin": "added by /config"})
        result = self.run_script()
        self.assertEqual(result.returncode, 3)
        self.assertIn('+  "plugin": "added by /config"', result.stderr)
        self.assertEqual(self.read(self.target), {"theme": "dark", "plugin": "added by /config"})

    def test_a_live_file_the_harness_never_wrote_is_kept(self):
        self.write(self.base, {"theme": "dark"})
        self.write(self.target, {"theme": "light"})
        self.assertEqual(self.run_script().returncode, 3)
        self.assertEqual(self.read(self.target), {"theme": "light"})
        self.assertFalse(self.state.exists())

    def test_model_and_effort_changes_are_not_drift_and_the_repo_values_come_back(self):
        self.install({"model": "opus", "effortLevel": "high", "theme": "dark"})
        self.write(self.target, {"model": "sonnet", "effortLevel": "low", "theme": "dark"})
        result = self.run_script()
        self.assertEqual((result.returncode, result.stdout), (0, "wrote settings.json\n"))
        self.assertEqual(self.read(self.target), {"model": "opus", "effortLevel": "high", "theme": "dark"})

    def test_a_change_moved_into_the_repo_is_no_longer_drift_after_an_effort_change_too(self):
        self.install({"effortLevel": "high", "theme": "dark"})
        live = {"effortLevel": "low", "theme": "dark", "plugin": "added by /config"}
        self.write(self.target, live)
        self.assertEqual(self.run_script().returncode, 3)
        repo = {**live, "effortLevel": "high"}
        self.write(self.base, repo)
        result = self.run_script()
        self.assertEqual((result.returncode, result.stdout), (0, "wrote settings.json\n"))
        self.assertEqual(self.read(self.target), repo)

    def test_harness_force_overwrites_and_backs_up_the_old_file(self):
        self.install({"theme": "dark"})
        self.write(self.target, {"theme": "light"})
        result = self.run_script(force=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.read(self.target), {"theme": "dark"})
        backups = list(self.dir.glob("settings.json.harness-backup-*"))
        self.assertEqual([self.read(b) for b in backups], [{"theme": "light"}])


if __name__ == "__main__":
    unittest.main()
