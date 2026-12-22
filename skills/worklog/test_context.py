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

    def test_the_kind_of_a_project_item_shows_its_project(self):
        lines = {r.name: context.line(r) for r in context.rows(*self.uses)}
        self.assertIn(" plugin, project /dev/lab ", lines["cloudflare"])
        self.assertIn(" mcp, local /dev/site ", lines["playwright"])

    def test_a_folded_description_counts_whole(self):
        file = self.tmp / "SKILL.md"
        file.write_text("---\nname: abc\ndescription: >\n  " + "x" * 20 + "\n  " + "y" * 20 + "\n---\n")
        self.assertEqual(inventory.tokens(file), -(-(3 + 41) // 3))

    def test_the_total_counts_a_project_item_only_for_its_project(self):
        self.assertIn("8 of 12 unused in the last 90 days. Removing the unused would save about 240 tokens per "
                      "session, plus 69 in each /dev/lab session (", context.table(context.rows(*self.uses), 90))

    def test_a_new_item_is_marked_and_does_not_count_as_unused(self):
        (self.tmp / ".claude" / "skills" / "fresh").symlink_to(skill(self.mine / "skills" / "fresh", "x" * 4000))
        found = context.rows(*self.uses)
        fresh = next(r for r in found if r.name == "fresh")
        self.assertTrue(fresh.new)
        self.assertTrue(context.line(fresh).endswith("new"))
        self.assertEqual([r.name for r in found].index("fresh"), 8)  # after the 8 old unused items
        self.assertIn("8 of 13 unused in the last 90 days; 1 new item (added in the last 14 days) is not counted",
                      context.table(found, 90))

    def test_a_synced_account_skill_is_never_new(self):
        os.utime(self.tmp / ".claude" / "skills" / "synced" / "org" / "pdf" / "SKILL.md")  # claude.ai synced it now
        self.assertFalse(next(r for r in context.rows(*self.uses) if r.name == "pdf").new)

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

    def test_a_plugin_in_two_projects_shows_for_each(self):
        file = self.tmp / ".claude" / "plugins" / "installed_plugins.json"
        installed = json.loads(file.read_text())
        installs = installed["plugins"]["cloudflare@cloudflare"]
        installs.append({**installs[0], "projectPath": "/dev/shop"})
        file.write_text(json.dumps(installed))
        self.assertEqual([r.project for r in context.rows(*self.uses) if r.name == "cloudflare"],
                         ["/dev/lab", "/dev/shop"])

    def test_the_servers_of_a_plugin_are_part_of_its_row(self):
        self.write(self.session, attachment("deferred_tools_delta", ["mcp__plugin_frontend-design_figma__login"]))
        tokens = {r.name: r.tokens for r in context.rows(*self.uses)}
        self.assertEqual((len(tokens), tokens["frontend-design"]), (12, 72 + 14))

    def test_tools_announced_again_after_a_compaction_count_once(self):
        self.write(self.session, {"type": "system", "subtype": "compact_boundary"},
                   attachment("deferred_tools_delta", ["mcp__claude_ai_Context7__query-docs", "mcp__easel__chart"]),
                   attachment("mcp_instructions_delta", ["claude.ai Context7"], ["x" * 100]))
        self.assertEqual(inventory.loaded(), {"claude_ai_Context7": 46, "easel": 6})

    def test_a_server_the_session_dropped_does_not_count(self):
        self.write(self.session, attachment("deferred_tools_delta", removed=["mcp__easel__chart"]))
        self.assertEqual(inventory.loaded(), {"claude_ai_Context7": 46})

    def test_a_server_title_keeps_its_hyphens(self):
        newer = self.session.with_name("s2.jsonl")
        tools = ["mcp__claude-artifacts__publish", "mcp__plugin_claude-platform_docs__get_doc"]
        self.write(newer, attachment("deferred_tools_delta", tools),
                   attachment("mcp_instructions_delta", ["claude-artifacts", "plugin:claude-platform:docs"],
                              ["x" * 40, "y" * 80]))
        os.utime(newer, (time.time() + 60, time.time() + 60))
        self.assertEqual(inventory.loaded(), {"claude-artifacts": -(-(len(tools[0]) + 1 + 40) // 3),
                                              "plugin_claude-platform_docs": -(-(len(tools[1]) + 1 + 80) // 3)})

    def test_a_renamed_skill_counts_its_old_name_unless_another_skill_has_it_now(self):
        repo = self.tmp / "repo"
        for name in ("deck", "slideshow"):
            skill(repo / "skills" / name, "x" * 40)
        git(repo, "init", "-q")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "Add")
        git(repo, "mv", "skills/deck", "skills/board")
        git(repo, "mv", "skills/slideshow", "skills/show")
        git(repo, "commit", "-qm", "Rename")
        for name in ("board", "show"):
            (self.tmp / ".claude" / "skills" / name).symlink_to(repo / "skills" / name)
        uses = Counter({"deck": 3, "slideshow": 2})
        found = {r.name: r.uses for r in context.rows(uses, {name: self.day for name in uses})}
        self.assertEqual((found["show"], found["board"], found["deck"]), (2, 0, 3))


if __name__ == "__main__":
    unittest.main()
