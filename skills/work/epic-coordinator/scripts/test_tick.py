"""Tests for tick.sh and schedule.sh, with made-up gh, claude and launchctl commands."""
import json
import os
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SHELL = shutil.which("zsh") or "bash"  # launchd runs them with zsh; a computer without it, like CI, has bash


class Scheduled(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.folder = self.home / "epics" / "demo"
        self.folder.mkdir(parents=True)
        (self.folder / "epic.json").write_text(json.dumps({"owner": "acme", "tickets": ["ABC-1"], "tasks": {},
                                                           "hours": [0, 24]}))
        skills = self.home / ".claude" / "skills"
        skills.mkdir(parents=True)
        (skills / "epic-coordinator").symlink_to(SCRIPTS.parent)
        self.command("gh", "echo me")
        self.command("claude", 'pwd > "$HOME/session"; printf "%s\\n" "$@" >> "$HOME/session"; echo Reported.')

    def command(self, name, script):
        """Puts a made-up command first in the PATH."""
        file = self.home / ".local" / "bin" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"#!/bin/sh\n{script}\n")
        file.chmod(0o755)

    def run_script(self, *command):
        env = {**os.environ, "HOME": str(self.home), "EPICS_DIR": str(self.home / "epics"),
               "PATH": f"{self.home}/.local/bin:{os.environ['PATH']}"}
        return subprocess.run(command, env=env, capture_output=True, text=True, cwd="/")

    def tick(self):
        """Runs one tick. Returns its exit code, what it told Claude (None: no session) and the log."""
        code = self.run_script(SHELL, str(SCRIPTS / "tick.sh"), "demo").returncode
        session, log = self.home / "session", self.folder / "tick.log"
        return code, session.read_text() if session.exists() else None, log.read_text() if log.exists() else ""

    def test_a_change_starts_a_session_with_the_output(self):
        code, told, log = self.tick()
        self.assertEqual(code, 0)
        self.assertTrue(told.startswith(f"{self.folder}\n-p\n"), told)  # it starts in the epic's folder
        self.assertIn("\n/epic-coordinator demo\n", told)
        self.assertTrue(told.endswith("\n\nUSAGE due\n"), told)
        self.assertTrue(log.endswith(" ===\nUSAGE due\nReported.\n"), log)
        (self.home / "session").unlink()
        self.assertEqual(self.tick(), (0, None, log))  # nothing changed since: no second session

    def test_a_quiet_tick_starts_no_session(self):
        self.run_script("python3", str(SCRIPTS / "check.py"), "demo", "--usage-done")
        self.assertEqual(self.tick(), (0, None, ""))

    def test_a_failed_check_starts_no_session(self):
        self.command("gh", "echo no network >&2; exit 1")
        code, told, log = self.tick()
        self.assertEqual((code, told), (1, None))
        self.assertTrue(log.endswith(" ===\ngh api user failed: no network\n"), log)

    def test_the_job_knows_the_epics_folder(self):
        self.command("launchctl", '[ "$1" = bootstrap ]')
        started = self.run_script(SHELL, str(SCRIPTS / "schedule.sh"), "demo", "start")
        self.assertIn("Started: com.user.epic-coordinator.demo", started.stdout)
        job = plistlib.loads((self.folder / "com.user.epic-coordinator.plist").read_bytes())
        self.assertEqual(job["EnvironmentVariables"], {"EPICS_DIR": str(self.home / "epics")})
        self.assertEqual(job["ProgramArguments"], ["/bin/zsh", str(SCRIPTS / "tick.sh"), "demo"])


if __name__ == "__main__":
    unittest.main()
