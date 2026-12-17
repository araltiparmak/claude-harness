"""Tests for context-report.py, on a made-up ~/.claude in a temporary folder."""
import contextlib
import importlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

cr = importlib.import_module("context-report")
import inventory


def skill(folder, description, typed=False):
    folder.mkdir(parents=True)
    extra = "disable-model-invocation: true\n" if typed else ""
    (folder / "SKILL.md").write_text(f"---\nname: {folder.name}\ndescription: {description}\n{extra}---\nBody\n")
    return folder


class ContextReport(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp = Path(folder.name).resolve()  # macOS: /var is a link to /private/var
        claude, mine, private, cache = tmp / ".claude", tmp / "harness", tmp / "private", tmp / "cache"
        self.patch(inventory, SKILLS=claude / "skills", PROJECTS=claude / "projects", SETTINGS=claude / "settings.json",
                   STATE=tmp / ".claude.json", PLUGINS=claude / "plugins")
        self.patch(cr, SKILLS=claude / "skills", PROJECTS=claude / "projects", PLUGINS=claude / "plugins",
                   ROOTS=((mine, "own"), (private, "private")))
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
        day = time.strftime("%Y-%m-%d")
        lines = [{"timestamp": f"{day}T09:00:00Z", "message": {"content": [
                     {"type": "tool_use", "name": "Skill", "input": {"skill": "pr"}},
                     {"type": "tool_use", "name": "Skill", "input": {"skill": "anthropic-skills:pdf"}},
                     {"type": "tool_use", "name": "mcp__context__query", "input": {}}]}},
                 {"timestamp": f"{day}T10:00:00Z", "message": {
                     "content": "<command-name>/frontend-design:frontend-design</command-name>"}},
                 {"timestamp": f"{day}T11:00:00Z", "message": {"content": "<command-name>/pr</command-name>"}}]
        session = claude / "projects" / "-dev-site" / "s1.jsonl"
        session.parent.mkdir(parents=True)
        lines += [{"type": "attachment", "attachment": {"type": "deferred_tools_delta", "addedNames": [
                      "WebSearch", "mcp__claude_ai_Context7__query-docs", "mcp__easel__chart"]}},
                  {"type": "attachment", "attachment": {"type": "mcp_instructions_delta",
                      "addedNames": ["claude.ai Context7"], "addedBlocks": ["x" * 100]}}]
        session.write_text("\n".join(json.dumps(entry) for entry in lines) + "\nnot json\n")
        old = claude / "projects" / "-dev-site" / "old.jsonl"  # older than the period: not read
        old.write_text(json.dumps({"timestamp": "2020-01-01T00:00:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "deck"}}]}}))
        stamp = time.time() - 200 * 86400
        os.utime(old, (stamp, stamp))
        for made in [*tmp.rglob("SKILL.md"), *(plugins / "synced").glob("*/*")]:  # added long ago: not new
            os.utime(made, (stamp, stamp))
        self.day, self.tmp, self.mine = day, tmp, mine

    def patch(self, module, **values):
        """Sets attributes of a module until the test ends."""
        patcher = mock.patch.multiple(module, **values)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_every_item_with_its_kind_cost_and_uses_unused_first(self):
        found = {r.name: [r.kind, r.tokens, r.uses, r.last] for r in cr.rows(90)}
        self.assertEqual(found, {
            "deck": ["own", 101, 0, ""], "coach": ["private", 12, 0, ""], "notes": ["local", 7, 0, ""],
            "cloudflare": ["plugin, project /dev/lab", 52, 0, ""], "productivity": ["plugin, account", 22, 0, ""],
            "playwright": ["mcp, local, /dev/site", None, 0, ""],
            "pr": ["external", 8, 2, self.day], "pdf": ["account", 26, 1, self.day],
            "frontend-design": ["plugin", 54, 1, self.day], "context": ["mcp, user", None, 1, self.day],
            "claude.ai Context7": ["mcp, claude.ai", 34, 0, ""], "easel": ["mcp, other", 5, 0, ""]})
        self.assertEqual([r.name for r in cr.rows(90)][:3], ["deck", "cloudflare", "claude.ai Context7"])

    def test_a_folded_description_counts_whole(self):
        file = self.tmp / "SKILL.md"
        file.write_text("---\nname: abc\ndescription: >\n  " + "x" * 20 + "\n  " + "y" * 20 + "\n---\n")
        self.assertEqual(inventory.tokens(file), -(-(3 + 41) // 4))

    def test_the_table_totals_what_removing_the_unused_saves(self):
        self.assertIn("8 of 12 unused in the last 90 days. Removing the unused would save about 233 tokens",
                      cr.table(cr.rows(90), 90))

    def test_a_new_item_is_marked_and_does_not_count_as_unused(self):
        (self.tmp / ".claude" / "skills" / "fresh").symlink_to(skill(self.mine / "skills" / "fresh", "x" * 4000))
        found = cr.rows(90)
        fresh = next(r for r in found if r.name == "fresh")
        self.assertTrue(fresh.new)
        self.assertTrue(cr.line(fresh).endswith("new"))
        self.assertEqual([r.name for r in found].index("fresh"), 8)  # after the 8 old unused items
        self.assertIn("8 of 13 unused in the last 90 days; 1 new item (added in the last 14 days) is not counted", cr.table(found, 90))

    def test_a_synced_account_skill_is_never_new(self):
        os.utime(self.tmp / ".claude" / "skills" / "synced" / "org" / "pdf" / "SKILL.md")  # claude.ai synced it now
        self.assertFalse(next(r for r in cr.rows(90) if r.name == "pdf").new)

    def test_each_unused_kind_says_where_to_remove_it(self):
        report = cr.table(cr.rows(90), 90)
        self.assertIn('  local, own, private: "<name>": "off" under skillOverrides', report)
        self.assertIn("  plugin, project: claude plugin disable <plugin id> --scope project", report)
        self.assertIn('  mcp, claude.ai: {"serverName": "<name>"} under deniedMcpServers', report)
        self.assertNotIn("external", report.split("by kind:")[1])  # pr is used
        self.assertTrue(report.endswith(cr.HARNESS))

    def test_the_report_changes_no_file(self):
        before = {f: f.stat().st_mtime for f in self.tmp.rglob("*") if f.is_file()}
        with contextlib.redirect_stdout(io.StringIO()):
            cr.main([])
        self.assertEqual(before, {f: f.stat().st_mtime for f in self.tmp.rglob("*") if f.is_file()})


if __name__ == "__main__":
    unittest.main()
