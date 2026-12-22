"""Tests for page.py."""
import json
import os
import re
import time
import unittest

import inventory
import page
import usage
from testkit import Base, pr, session


class Pages(Base):
    def test_tickets_under_small_share_one_box_with_their_sum(self):
        data = self.collect([session(1, ["ABC-1"], page.SMALL), session(2, ["ABC-3"], 1.5),
                             session(3, ["ABC-4"], 0.3)])
        boxes = page.Page(data).ticket_boxes(data["tickets"], 1, "tickets")
        self.assertEqual(len(boxes), 2)  # ABC-1 at exactly SMALL keeps its own box
        self.assertIn("Smaller tickets", boxes[1])
        self.assertIn(f"that cost less than ${page.SMALL:.2f} each", boxes[1])
        self.assertTrue(all(usd in boxes[1] for usd in ("$1.80", "$1.50", "$0.30")))

    def test_page_shows_time_and_cost_and_every_usage_section(self):
        data = self.collect([session(1, ["ABC-1"], 2.0), session(2, edits=False, repo="tools")])
        text = page.Page(data).write(self.tmp / "report.html").read_text()
        for part in ("Using Claude well", "Tokens and context", "$2.00", "1.0h", "at API list prices"):
            self.assertIn(part, text)
        self.assertNotIn("sessions that recorded it", text)
        del data["unmapped"][0]["active"]  # a session recorded before time was kept
        data.update(minutes=30, timed=1)
        self.assertIn("from the 1 of 2 sessions that recorded it", page.Page(data).write(self.tmp / "r.html").read_text())

    def test_code_reviews_group_by_status_with_merged_folded(self):
        statuses = ["merged", "open", "closed", "draft", "open"]
        reviewed = [pr(n, "", f"b{n}", author="teammate", status=st) for n, st in enumerate(statuses, 1)]
        data = self.collect([session(1)], reviewed=reviewed)
        html = "".join(page.Page(data).work())
        reviews = html[html.index("Code reviews"):]
        shown = re.findall(r"pull/(\d+)", reviews)
        self.assertEqual(list(dict.fromkeys(shown)), ["4", "2", "5", "3", "1"])  # an open pair keeps its order
        groups = re.findall(r'<details( open="open")?><summary><span class="status (\w+)">.*?</span>'
                            r'<span class="count"> (\d+)</span>', reviews)
        self.assertEqual(groups, [(' open="open"', "draft", "1"), (' open="open"', "open", "2"),
                                  (' open="open"', "closed", "1"), ("", "merged", "1")])  # merged starts folded

    def test_no_resolved_count_and_a_cost_per_ticket(self):
        data = self.collect([session(1, ["ABC-1"], 2.0), session(2, ["ABC-3"], 1.0)])
        view = page.Page(data)
        self.assertNotIn("resolved", " ".join(label for _, label in view.headline()))
        claude = view.using_claude()
        self.assertIn("<td>Cost per ticket</td><td>$1.50</td>", claude)  # $3.00 over 2 tickets
        for gone in ("resolved", "Failed tool calls per session", "not on Sonnet"):
            self.assertNotIn(gone, claude)

    def test_hours(self):
        self.assertEqual((page.hours(0), page.hours(3), page.hours(90)), ("-", "<0.1h", "1.5h"))

    def test_misc_lists_what_loaded_unused_with_its_share_of_the_cached_context(self):
        for name, description in (("deck", "x" * 30), ("todo", "x" * 30), ("explain", "x" * 293)):
            (inventory.SKILLS / name).mkdir(parents=True)
            file = inventory.SKILLS / name / "SKILL.md"
            file.write_text(f"---\nname: {name}\ndescription: {description}\n---\n")
            os.utime(file, (time.time() - 200 * 86400,) * 2)  # added long ago: not new
        (inventory.SKILLS / "synced").mkdir()  # a folder Claude Code keeps there, not a skill
        inventory.STATE.write_text(json.dumps({"projects": {"/dev/site": {"mcpServers": {"playwright": {}}}}}))
        cached = {"Opus": {"in": 0, "out": 0, "read": 1_000_000, "write": 0}}  # $0.20 of cache reads
        rows = [{**session(1, used={"skill": {"deck": 2}}), "context": {"peak": 20_000, "avg": 10_000, "compactions": 0},
                 "tokens_by_model": cached},
                {**session(2, used={"command": {"todo": 1, "clear": 1}}), "context": {"peak": 20_000, "avg": 10_000, "compactions": 0},
                 "tokens_by_model": cached}]
        self.patch(usage, recent=lambda rows: rows)  # the sessions above have fixed dates
        data = self.collect(rows)
        unused = data["usage"]["unused"]
        self.assertEqual([(u["name"], u["kind"], u["tokens"]) for u in unused],
                         [("explain", "skill", 100), ("playwright", "MCP server, in /dev/site", None)])
        self.assertAlmostEqual(unused[0]["usd"], 2 * 100 / 10_000 * 0.20)  # 1% of the context in 2 sessions
        self.assertIsNone(unused[1]["usd"])
        misc = page.Page(data).misc()
        self.assertIn("Not used in the last 90 days: 2 items", misc)
        self.assertIn("<h2>Misc", misc)


if __name__ == "__main__":
    unittest.main()
