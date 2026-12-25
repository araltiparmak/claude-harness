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
        self.target = self.dir / "settings.json"

    def install(self, settings, repo="a", force=False, profile=None):
        """One run for a repo with these settings, and the profile of this machine if it has one."""
        source = self.dir / f"{repo}.json"
        source.write_text(json.dumps(settings))
        env = {**os.environ, "HARNESS_FORCE": "1" if force else ""}
        args = [sys.executable, str(SCRIPT), source, self.target, self.dir / ".harness" / f"{repo}.last.json"]
        if profile is not None:
            args.append(self.dir / "profile.json")
            args[-1].write_text(json.dumps(profile))
        return subprocess.run(args, capture_output=True, text=True, env=env)

    def live(self, data=None):
        if data is not None:
            self.target.write_text(json.dumps(data))
        return json.loads(self.target.read_text())

    def test_two_repos_share_the_file_and_each_takes_out_only_its_own_entries(self):
        a = {"env": {"A": "1", "OLD": "1"}, "allow": ["x", "old"], "gone": True, "hooks": {"Stop": ["h"]}}
        b = {"env": {"B": "2"}, "allow": ["y"], "theme": "dark"}
        self.assertEqual([self.install(a).returncode, self.install(b, "b").returncode], [0, 0])
        self.assertEqual(self.install({"env": {"A": "3"}, "allow": ["x"]}).stdout, "wrote settings.json\n")
        both = {"env": {"A": "3", "B": "2"}, "allow": ["x", "y"], "theme": "dark"}
        self.assertEqual(self.live(), both)
        self.assertEqual(self.install(b, "b").returncode, 0)
        live = self.live()
        live["allow"].sort()
        self.assertEqual(live, both)

    def test_an_entry_added_outside_stays(self):
        self.install({"plugins": {"a": True}})
        self.live({"plugins": {"a": True, "b": True}, "theme": "light"})
        self.assertEqual(self.install({"plugins": {"a": False}}).returncode, 0)
        self.assertEqual(self.live(), {"plugins": {"a": False, "b": True}, "theme": "light"})

    def test_a_change_to_an_entry_of_the_repo_is_shown_and_kept_until_the_repo_has_it(self):
        self.install({"theme": "dark", "deny": ["x", "y"]})
        self.live({"theme": "light", "deny": ["x"]})
        result = self.install({"theme": "dark", "deny": ["x", "y"]})
        self.assertEqual(result.returncode, 3)
        self.assertIn('  theme: live "light", repo "dark"\n  deny: gone, repo has "y"\n', result.stderr)
        self.assertEqual(self.live(), {"theme": "light", "deny": ["x"]})
        self.assertEqual(self.install({"theme": "light", "deny": ["x"]}).returncode, 0)

    def test_a_different_value_in_a_file_never_installed_to_is_kept(self):
        self.live({"theme": "light"})
        self.assertEqual(self.install({"theme": "dark"}).returncode, 3)
        self.assertEqual(self.live(), {"theme": "light"})

    def test_model_and_effort_changes_do_not_stop_it_and_the_repo_values_come_back(self):
        self.install({"model": "opus"})
        self.live({"model": "sonnet", "modelSettings": {"m": {"effortLevel": "low"}}})
        self.assertEqual(self.install({"model": "opus"}).returncode, 0)
        self.assertEqual(self.live(), {"model": "opus", "modelSettings": {"m": {"effortLevel": "low"}}})

    def test_a_profile_goes_on_top_and_leaves_when_the_machine_drops_it(self):
        base = {"theme": "dark", "deny": ["x"]}
        profile = {"theme": "light", "deny": ["y"], "modelSettings": {"m": {"effortLevel": "high"}}}
        self.assertEqual(self.install(base, profile=profile).returncode, 0)
        self.assertEqual(self.live(), {**profile, "deny": ["y", "x"]})
        self.assertEqual(self.install(base, profile=profile).stdout, "settings.json is current\n")
        self.assertEqual(self.install(base).returncode, 0)
        self.assertEqual(self.live(), base)

    def test_harness_force_overwrites_and_backs_up_the_old_file(self):
        self.install({"theme": "dark"})
        self.live({"theme": "light"})
        self.assertEqual(self.install({"theme": "dark"}, force=True).returncode, 0)
        self.assertEqual(self.live(), {"theme": "dark"})
        backups = list(self.dir.glob("settings.json.harness-backup-*"))
        self.assertEqual([json.loads(b.read_text()) for b in backups], [{"theme": "light"}])


if __name__ == "__main__":
    unittest.main()
