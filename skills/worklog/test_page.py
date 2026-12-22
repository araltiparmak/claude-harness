"""Tests for page.py."""
import time
import unittest

import page
from testkit import Base, session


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
        for part in ("Using Claude well", "Tokens and context", "$2.00", "1.0h", "at API list prices",
                     "Nothing to change this period"):
            self.assertIn(part, text)
        self.assertNotIn("sessions that recorded it", text)
        del data["unmapped"][0]["active"]  # a session recorded before time was kept
        data.update(minutes=30, timed=1)
        self.assertIn("from the 1 of 2 sessions that recorded it", page.Page(data).write(self.tmp / "r.html").read_text())

    def test_a_period_with_only_a_free_review_session_has_a_page(self):
        view = page.Page(self.collect([session(1, cost=0.0, edits=False, review=True)]))
        self.assertEqual(view.groups, {})  # nothing paid, and GitHub lists no reviewed pull request
        self.assertIn("Overview", view.write(self.tmp / "report.html").read_text())


if __name__ == "__main__":
    unittest.main()
