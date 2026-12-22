"""Tests for check-page.py: the template passes, and each rule finds a page that breaks it."""
import contextlib
import importlib
import io
import tempfile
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

    def test_an_anchor_needs_an_id(self):
        page = TASK + '<a href="#q7">Q-7</a><a href="#task-1">Task 1</a><a href="#">Later</a>'
        self.assertEqual(problems(page), ["anchor: #q7 has no id"])

    def test_an_external_link_needs_a_reference(self):
        page = TASK + REFERENCES + '<a href="https://example.com/a">A</a><a href="https://example.com/b">B</a>'
        self.assertEqual(problems(page), ["ref: https://example.com/b is not in References"])

    def test_a_badge_shows_one_of_the_three_statuses(self):
        self.assertEqual(problems(TASK.replace("st-todo", "st-open")), ["status: badge with class st st-open"])
        self.assertEqual(problems(TASK.replace("st-todo", "")), ["status: badge with class st"])
        self.assertEqual(problems(TASK.replace("st-todo", "st-done")), ["status: st-done shows 'To do'"])

    def test_every_task_needs_criteria_and_the_last_one_is_the_tests_task(self):
        bare = '<details class="spec" id="task-2"><summary><span class="ty">BE</span></summary></details>'
        self.assertEqual(problems(TASK + bare), ["criteria: task-2 has no acceptance criteria",
                                                 "tests: the last task task-2 is not type QA"])
        self.assertEqual(problems(bare + TASK), ["criteria: task-2 has no acceptance criteria"])

    def test_the_command_fails_on_a_page_with_a_problem(self):
        out = io.StringIO()
        with tempfile.NamedTemporaryFile("w", suffix=".html") as page, contextlib.redirect_stdout(out):
            page.write('<a href="#q7">Q-7</a>')
            page.flush()
            self.assertEqual([check.main([str(TEMPLATE)]), check.main([page.name])], [0, 1])
        self.assertEqual(out.getvalue().splitlines(), ["OK", "anchor: #q7 has no id"])


if __name__ == "__main__":
    unittest.main()
