"""Tests for habits.py: the measures and the tips."""
import unittest

import habits
from testkit import Base, session


class Measures(Base):
    def test_tips_show_only_past_their_lines_and_with_enough_sessions(self):
        heavy = {"context": {"peak": 150_000, "avg": 90_000, "compactions": 1}, "interrupts": 1, "edits": False}
        rows = [session(n, **heavy) for n in range(1, 7)]
        found = " ".join(f for f, _ in habits.tips(habits.measures(rows)))
        for words in ("past 100k", "changed no files", "stopped Claude", "compacted"):
            self.assertIn(words, found)
        self.assertNotIn("only asked questions", found)  # no tip on the model of question sessions
        self.assertNotIn("Tool calls failed", found)
        self.assertEqual(habits.tips(habits.measures(rows[:4])), [])
        healthy = {"tokens_by_model": {"Opus": {"in": 1, "out": 10, "read": 95, "write": 4}}}
        self.assertEqual(habits.tips(habits.measures([session(n, **healthy) for n in range(1, 7)])), [])

    def test_new_tips_and_measures(self):
        ctx = {"peak": 300_000, "avg": 200_000, "compactions": 0, "replies": 10, "over200": 5}
        rows = [session(n, context=ctx, pauses=1, switches=2, lines=[10, 4]) for n in range(1, 7)]
        m = habits.measures(rows)
        found = " ".join(f for f, _ in habits.tips(m))
        for words in ("more than 200k tokens", "break of more than an hour", "changed model"):
            self.assertIn(words, found)
        self.assertEqual((m["lines"], m["late"], m["paused"], m["switched"]), ([60, 24], 0.5, 6, 6))
        self.assertEqual(m["out_per_prompt"], 10 / 3)

    def test_a_measure_counts_only_the_sessions_that_recorded_it(self):
        earlier = {key: value for key, value in session(1, cost=5.0).items() if key not in ("context", "prompts")}
        big = {"peak": 150_000, "avg": 90_000, "compactions": 0}
        m = habits.measures([earlier, session(2, context=big), session(3), session(4, cost=2.0, prompts=9)])
        self.assertEqual((m["cost"], m["big"], m["rated"], m["prompts"]), (9.0, 1 / 4, 3, 5))
        self.assertEqual(m["context"], {"sessions": 3, "avg": 50_000, "peak_avg": 83_333, "peak": 150_000, "big": 1})

    def test_most_expensive_sessions_come_first(self):
        m = habits.measures([session(1, cost=1.0), session(2, cost=5.0), session(3, cost=2.0)])
        self.assertEqual([r["id"] for r in m["top"]], ["s2", "s3", "s1"])


if __name__ == "__main__":
    unittest.main()
