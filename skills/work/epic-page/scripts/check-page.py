#!/usr/bin/env python3
"""Checks an epic page before a publish. It prints one line for each problem, or "OK".

Usage: check-page.py <page.html>

Checks:
  anchor    every href="#x" points to an element with id="x"
  ref       every external link outside References also has an entry in References (ol.refs)
  status    a status badge has only st-todo, st-wip or st-done, with the text of that status
  criteria  every task (details.spec) has at least one acceptance criterion (ul.ac li)
  tests     the last task is the Tests task (type QA)
Exit code 1 when a problem exists.
"""
import sys
from html.parser import HTMLParser
from pathlib import Path

STATUS = {"st-todo": "To do", "st-wip": "In progress", "st-done": "Done"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Element:
    """A tag with its attributes, all the text in it and all the elements in it, at any depth."""

    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.text, self.inner = tag, attrs, "", []
        self.classes = (attrs.get("class") or "").split()

    def find(self, tag, cls=None):
        return [e for e in self.inner if e.tag == tag and (cls is None or cls in e.classes)]


class Page(HTMLParser):
    """Reads a page into `root`, an element that holds every other one."""

    def __init__(self, html):
        super().__init__()
        self.root = Element("", {})
        self.open = [self.root]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        element = Element(tag, dict(attrs))
        for outer in self.open:
            outer.inner.append(element)
        if tag not in VOID:
            self.open.append(element)

    def handle_endtag(self, tag):
        if tag in [e.tag for e in self.open]:  # <br/> also calls this, and br is never open
            closed = None
            while closed != tag:
                closed = self.open.pop().tag

    def handle_data(self, data):
        for outer in self.open:
            outer.text += data


def link_problems(page):
    ids = {e.attrs.get("id") for e in page.inner}
    urls = sorted({a.attrs.get("href") or "" for a in page.find("a")})
    listed = {a.attrs.get("href") for refs in page.find("ol", "refs") for a in refs.find("a")}
    for url in urls:
        if url.startswith("#") and url != "#" and url[1:] not in ids:
            yield f"anchor: {url} has no id"
    for url in urls:
        if url.startswith("http") and url not in listed:
            yield f"ref: {url} is not in References"


def badge_problems(page):
    for badge in page.find("span", "st"):
        kinds, text = [c for c in badge.classes if c.startswith("st-")], badge.text.strip()
        if len(kinds) != 1 or kinds[0] not in STATUS:
            yield f"status: badge with class {' '.join(badge.classes)}"
        elif text != STATUS[kinds[0]]:
            yield f"status: {kinds[0]} shows '{text}'"


def task_problems(page):
    tasks = page.find("details", "spec")
    for task in tasks:
        if not any(criteria.find("li") for criteria in task.find("ul", "ac")):
            yield f"criteria: {task.attrs.get('id')} has no acceptance criteria"
    if tasks and not any("QA" in pill.text for pill in tasks[-1].find("span", "ty")):
        yield f"tests: the last task {tasks[-1].attrs.get('id')} is not type QA"


def problems(page):
    """One line for each rule that the page breaks."""
    return [*link_problems(page), *badge_problems(page), *task_problems(page)]


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    found = problems(Page(Path(argv[0]).read_text(encoding="utf-8")).root)
    print("\n".join(found) or "OK")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
