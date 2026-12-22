"""Tests for the uses in usage.py and for the context command, which counts them."""
import json
import unittest
from datetime import date, timedelta

import inventory
import ledger
import tickets
import usage
import worklog as w
from testkit import Base, quiet, session


class Uses(Base):
    def test_uses_count_skills_commands_subagents_and_servers_with_their_last_day(self):
        self.clock("UTC")
        rows = [session(1, used={"skill": {"pr": 1}, "command": {"pr": 1, "deck": 1}, "agent": {"Explore": 2}}),
                session(3, used={"skill": {"pr": 1}, "mcp": {"context": 4}})]
        names, last = usage.uses_of(rows)
        self.assertEqual(names, {"pr": 3, "deck": 1, "Explore": 2, "mcp:context": 4})  # deck may be an old name
        self.assertEqual(last, {"pr": "2026-11-03", "deck": "2026-11-01", "Explore": "2026-11-01",
                                "mcp:context": "2026-11-03"})

    def test_context_counts_every_session_of_its_days_those_in_exclude_repos_too(self):
        self.patch(tickets, EXCLUDE_REPOS=["api"])
        (inventory.SKILLS / "deck").mkdir(parents=True)
        (inventory.SKILLS / "deck" / "SKILL.md").write_text("---\nname: deck\ndescription: Builds decks\n---\n")
        start = [(date.today() - timedelta(days=ago)).isoformat() + "T12:00:00Z" for ago in (10, 100)]
        ledger.LEDGER.write_text(json.dumps({**session(1, used={"command": {"deck": 2}}), "start": start[0]}) + "\n" +
                                 json.dumps({**session(2, used={"skill": {"deck": 5}}), "start": start[1]}) + "\n")
        out = quiet(w.show_context, ["30"])
        deck = next(line.split() for line in out.splitlines() if " deck " in line)
        self.assertEqual(deck[1:], ["deck", "local", "6", "2", ledger.local_day(start[0])])
        self.assertIn("0 of 1 unused in the last 30 days.", out)


if __name__ == "__main__":
    unittest.main()
