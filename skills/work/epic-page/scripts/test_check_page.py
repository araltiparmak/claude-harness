"""Tests for check-page.py: the template passes, and each rule finds a page that breaks it."""
import importlib
import unittest
from pathlib import Path

check = importlib.import_module("check-page")

TEMPLATE = Path(__file__).resolve().parents[1] / "template.html"
TASK = """<details class="spec" id="task-1"><summary><b>Task 1</b> <span class="st st-todo">To do</span>
<span class="ty">QA</span></summary><p>Before</p>
<h4>Acceptance criteria</h4><ul class="ac"><li>One.</li></ul></details>"""
REFERENCES = '<ol class="refs"><li id="r1"><a href="https://example.com/a">A</a></li></ol>'


def problems(html):
    return list(check.problems(check.Page(html).root))


class CheckPage(unittest.TestCase):
    def test_the_template_and_a_small_page_pass(self):
        self.assertEqual(problems(TEMPLATE.read_text(encoding="utf-8")), [])
        self.assertEqual(problems(TASK + REFERENCES), [])

    def test_a_tag_that_closes_itself_ends_nothing(self):
        for tag in ("<br>", "<br/>", '<img src="a.svg" alt="" />', "</section>"):
            self.assertEqual(problems(TASK.replace("Before", f"Before{tag}")), [], tag)

    def test_every_task_needs_criteria_and_the_last_one_is_the_tests_task(self):
        bare = '<details class="spec" id="task-2"><summary><span class="ty">BE</span></summary></details>'
        self.assertEqual(problems(TASK + bare), ["criteria: task-2 has no acceptance criteria",
                                                 "tests: the last task task-2 is not type QA"])
        self.assertEqual(problems(bare + TASK), ["criteria: task-2 has no acceptance criteria"])


if __name__ == "__main__":
    unittest.main()
