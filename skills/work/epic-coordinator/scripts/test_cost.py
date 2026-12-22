"""Tests for cost.py, on made-up transcripts."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cost

CONFIG = {"tickets": ["ABC-1"], "since": "2026-12-01", "estimate": [40, 60], "extra_sessions": ["listed"]}
COMMAND = ("<command-message>epic-coordinator</command-message>\n<command-name>/epic-coordinator</command-name>\n"
           "<command-args>{}</command-args>")
SESSION_JOB = ("Run python3 ~/.claude/skills/epic-coordinator/scripts/check.py {0} --cron. "
               "Otherwise run /epic-coordinator {0}.")
OLD_TICK = ("check.py already ran for this tick. Do not run it again. Its output is below.\n"
            "Run the steps of /epic-coordinator {} from step 2 on, with this output.\n\nUSAGE due")


class Cost(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.projects = Path(folder.name)
        patcher = mock.patch.multiple(cost, PROJECTS=self.projects, price=lambda usage: usage["dollars"])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.minute = 0

    def line(self, role, content, **more):
        self.minute += 1
        return {"type": role, "timestamp": f"2026-12-02T09:{self.minute:02d}:00Z", "gitBranch": "main",
                "message": {"content": content}, **more}

    def prompt(self, text):
        return self.line("user", text)

    def reply(self, dollars, *blocks, model="claude-sonnet-5-6", **more):
        line = self.line("assistant", list(blocks), **more)
        line["message"].update(id=f"m{self.minute}", model=model, usage={"dollars": dollars})
        return line

    def session(self, name, *lines, subagent=()):
        file = self.projects / "project" / f"{name}.jsonl"
        for path, content in ((file, lines), (file.with_suffix("") / "subagents" / "a.jsonl", subagent)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(line) + "\n" for line in content))
        return file

    def cost(self):
        """{part: (cost, sessions)} of the epic named demo."""
        return {part: (row["cost"], row["sessions"]) for part, row in cost.usage(CONFIG, "demo").items()}

    def test_every_way_to_run_the_coordinator_counts(self):
        prompts = [COMMAND.format("demo"), COMMAND.format("demo start"), SESSION_JOB.format("demo"),
                   OLD_TICK.format("demo"), COMMAND.format("demo\n\nThe scheduled check already ran for this tick"),
                   [{"type": "image"}, {"type": "text", "text": COMMAND.format("demo")}]]
        for i, prompt in enumerate(prompts):
            self.session(f"s{i}", self.prompt(prompt), self.reply(1), self.line("user", [{"type": "tool_result"}]),
                         self.reply(2), self.prompt("Now something else"), self.reply(9))
        self.assertEqual(self.cost(), {"work": (0, 0), "coordinator": (18, 6)})

    def test_another_epic_with_a_longer_name_does_not_count(self):
        for name in ("demo-2", "new-demo"):
            for i, text in enumerate((COMMAND, SESSION_JOB, OLD_TICK)):
                self.session(f"{name}{i}", self.prompt(text.format(name)), self.reply(1))
        self.session("talk", self.prompt("What does /epic-coordinator demo do?"), self.reply(1))
        self.assertEqual(self.cost(), {"work": (0, 0), "coordinator": (0, 0)})

    def test_work_counts_by_branch_skill_or_listed_session(self):
        self.session("branch", self.prompt("Go"), self.reply(1, gitBranch="feat/abc-1-export"),
                     self.reply(8, gitBranch="feat/ABC-12"))
        self.session("command", self.prompt("<command-name>/demo</command-name>"), self.reply(2))
        self.session("tool", self.prompt("Go"),
                     self.reply(3, {"type": "tool_use", "name": "Skill", "input": {"skill": "demo"}}))
        self.session("listed", self.prompt("Go"), self.reply(4))
        self.session("other", self.prompt("Go"),
                     self.reply(8, {"type": "tool_use", "name": "Skill", "input": {"skill": "deck"}}))
        self.assertEqual(self.cost()["work"], (10, 4))

    def test_a_subagent_counts_for_the_prompt_that_started_it(self):
        first, helper = self.prompt("Go"), self.reply(5, isSidechain=True)
        self.session("s", first, self.prompt(COMMAND.format("demo")), self.reply(1), subagent=[helper])
        self.assertEqual(self.cost()["coordinator"], (1, 1))

    def test_a_reply_counts_once_and_a_reply_without_a_model_not_at_all(self):
        written_twice = self.reply(1)
        self.session("listed", self.prompt("Go"), written_twice, written_twice, self.reply(7, model="<synthetic>"))
        old = self.session("old", self.prompt(COMMAND.format("demo")), self.reply(1))
        os.utime(old, (0, 0))  # last written before the epic began
        self.assertEqual(self.cost(), {"work": (1, 1), "coordinator": (0, 0)})

    def test_the_table_and_the_page_document(self):
        self.session("listed", self.prompt("Go"), self.reply(2.5),
                     self.prompt(COMMAND.format("demo")), self.reply(0.25))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(cost, "config", lambda epic: CONFIG):
            cost.main(["demo"])
            cost.main(["demo", "--db"])
        *table, document = out.getvalue().splitlines()
        self.assertEqual([line.split() for line in table[1:4]], [
            ["Work", "$2.50", "1", "0", "m"], ["Coordinator", "$0.25", "1", "0", "m"],
            ["Epic", "total", "$2.75", "estimate", "$40-60"]])
        document = json.loads(document)
        self.assertRegex(document.pop("updated"), r"^\d\d \w{3} \d\d:\d\d$")
        self.assertEqual(document, {"total": 2.75, "coordinator": 0.25, "estimate": [40, 60]})


if __name__ == "__main__":
    unittest.main()
