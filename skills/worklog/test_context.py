"""Tests for context.py and what it reads from inventory.py, on a made-up ~/.claude in a temporary folder.
Run: python3 -m unittest test_context"""
import json
import os
import subprocess
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

import context
import inventory


def skill(folder, description, typed=False):
    folder.mkdir(parents=True)
    extra = "disable-model-invocation: true\n" if typed else ""
    (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: {description}\n{extra}---\nBody\n")
    return folder


def git(repo, *args):
    """Runs git in a repo, with none of your git settings."""
    who = {f"GIT_{role}_{key}": value for role in ("AUTHOR", "COMMITTER")
           for key, value in (("NAME", "test"), ("EMAIL", "test@example.com"))}
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                   env={**os.environ, **who, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})


def attachment(kind, added=(), blocks=(), removed=()):
    return {"type": "attachment", "attachment": {"type": kind, "addedNames": list(added), "addedBlocks": list(blocks),
                                                 "removedNames": list(removed)}}


class Context(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp = Path(folder.name).resolve()  # macOS: /var is a link to /private/var
        claude, mine, private, cache = tmp / ".claude", tmp / "harness", tmp / "private", tmp / "cache"
        self.patch(inventory, SKILLS=claude / "skills", PROJECTS=claude / "projects", SETTINGS=claude / "settings.json",
                   STATE=tmp / ".claude.json", PLUGINS=claude / "plugins")
        self.patch(context, ROOTS=((mine, "own"), (private, "private")))
        links = claude / "skills"
        links.mkdir(parents=True)
        for source in (skill(mine / "skills" / "deck", "x" * 400), skill(private / "skills" / "coach", "x" * 40),
                       skill(cache / "repo" / "pr", "x" * 30), skill(mine / "skills" / "worklog", "x" * 400, typed=True)):
            (links / source.name).symlink_to(source)
        skill(links / "notes", "x" * 20)  # a real folder
        skill(links / "synced" / "org" / "pdf", "x" * 100)
        plugins = claude / "plugins"
        skill(tmp / "fd" / "skills" / "frontend-design", "x" * 200)
        skill(tmp / "cf" / "skills" / "workers", "x" * 200)
        skill(plugins / "synced" / "org" / "productivity~g2" / "skills" / "standup", "x" * 80)
        skill(plugins / "synced" / "org" / "design" / "skills" / "mock", "x" * 80)
        (plugins / "installed_plugins.json").write_text(json.dumps({"plugins": {
            "frontend-design@official": [{"scope": "user", "installPath": str(tmp / "fd")}],
            "cloudflare@cloudflare": [{"scope": "project", "projectPath": "/dev/lab", "installPath": str(tmp / "cf")}],
            "expo@official": [{"scope": "user", "installPath": str(tmp / "cf")}]}}))  # not enabled
        (claude / "settings.json").write_text(json.dumps({"enabledPlugins": {
            "frontend-design@official": True, "expo@official": False, "design@synced": False}}))
        (tmp / ".claude.json").write_text(json.dumps({"mcpServers": {"context": {}},
                                                      "projects": {"/dev/site": {"mcpServers": {"playwright": {}}}}}))
        self.session = claude / "projects" / "-dev-site" / "s1.jsonl"
        self.session.parent.mkdir(parents=True)
        self.write(self.session, attachment("deferred_tools_delta", ["WebSearch", "mcp__claude_ai_Context7__query-docs",
                                                                     "mcp__easel__chart"]),
                   attachment("mcp_instructions_delta", ["claude.ai Context7"], ["x" * 100]))
        stamp = time.time() - 200 * 86400
        for made in [*tmp.rglob("SKILL.md"), *(plugins / "synced").glob("*/*")]:  # added long ago: not new
            os.utime(made, (stamp, stamp))
        self.day, self.tmp, self.mine = time.strftime("%Y-%m-%d"), tmp, mine
        used = Counter({"pr": 2, "anthropic-skills:pdf": 1, "frontend-design:frontend-design": 1, "mcp:context": 1})
        self.uses = used, {name: self.day for name in used}

    def patch(self, module, **values):
        """Sets attributes of a module until the test ends."""
        patcher = mock.patch.multiple(module, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def write(file, *entries):
        """Adds transcript lines to a file."""
        with file.open("a") as out:
            out.write("".join(json.dumps(entry) + "\n" for entry in entries))

    def test_every_item_with_its_kind_cost_and_uses_unused_first(self):
        found = {r.name: [r.kind, r.tokens, r.uses, r.last] for r in context.rows(*self.uses)}
        self.assertEqual(found, {
            "deck": ["own", 135, 0, ""], "coach": ["private", 15, 0, ""], "notes": ["local", 9, 0, ""],
            "cloudflare": ["plugin, project", 69, 0, ""], "productivity": ["plugin, account", 29, 0, ""],
            "playwright": ["mcp, local", None, 0, ""],
            "pr": ["external", 11, 2, self.day], "pdf": ["account", 35, 1, self.day],
            "frontend-design": ["plugin", 72, 1, self.day], "context": ["mcp, user", None, 1, self.day],
            "claude.ai Context7": ["mcp, claude.ai", 46, 0, ""], "easel": ["mcp, other", 6, 0, ""]})
        self.assertEqual([r.name for r in context.rows(*self.uses)][:3], ["deck", "cloudflare", "claude.ai Context7"])

    def test_the_total_counts_a_project_item_only_for_its_project(self):
        self.assertIn("8 of 12 unused in the last 90 days. Removing the unused would save about 240 tokens per "
                      "session, plus 69 in each /dev/lab session (", context.table(context.rows(*self.uses), 90))

    def test_what_turns_each_unused_item_off_by_where_it_goes(self):
        del self.uses[0]["anthropic-skills:pdf"]
        how = context.table(context.rows(*self.uses), 90).split("To turn the unused ones off:\n")[1]
        self.assertEqual(how.splitlines(), [  # not pr, which is used
            '  skillOverrides: "deck": "off", "anthropic-skills:pdf": "off", "coach": "off", "notes": "off"',
            "  run in /dev/lab: claude plugin disable cloudflare@cloudflare --scope project",
            '  deniedMcpServers: {"serverName": "claude.ai Context7"}',
            '  enabledPlugins: "productivity@synced": false',
            "  /plugin (a plugin or a built-in mod brings it), or /mcp per project: easel",
            "  run in /dev/site: claude mcp remove playwright -s local", context.HARNESS])


if __name__ == "__main__":
    unittest.main()
