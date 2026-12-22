"""Tests for the uses in usage.py and for the context command, which counts them."""
import unittest

import usage
from testkit import Base, session


class Uses(Base):
    def test_uses_count_skills_commands_subagents_and_servers_with_their_last_day(self):
        self.clock("UTC")
        rows = [session(1, used={"skill": {"pr": 1}, "command": {"pr": 1, "deck": 1}, "agent": {"Explore": 2}}),
                session(3, used={"skill": {"pr": 1}, "mcp": {"context": 4}})]
        names, last = usage.uses_of(rows)
        self.assertEqual(names, {"pr": 3, "deck": 1, "Explore": 2, "mcp:context": 4})  # deck may be an old name
        self.assertEqual(last, {"pr": "2026-11-03", "deck": "2026-11-01", "Explore": "2026-11-01",
                                "mcp:context": "2026-11-03"})


if __name__ == "__main__":
    unittest.main()
