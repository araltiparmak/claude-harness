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

STATUS = {"st-todo": "To do", "st-wip": "In progress", "st-done": "Done"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.anchors, self.links, self.refs = set(), [], [], set()
        self.stack = []  # open tags: (tag, classes, attrs)
        self.tasks = []  # [id, criteria count, types text]
        self.badge = None  # [classes, text] of the open status badge
        self.ty = None  # text of the open .ty pill

    def inside(self, tag, cls):
        return any(t == tag and cls in c for t, c, _ in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if a.get("id"):
            self.ids.add(a["id"])
        href = a.get("href") or ""
        if tag == "a" and href.startswith("#") and len(href) > 1:
            self.anchors.append(href[1:])
        if tag == "a" and href.startswith("http"):
            (self.refs.add(href) if self.inside("ol", "refs") else self.links.append(href))
        if tag == "details" and "spec" in cls:
            self.tasks.append([a.get("id", "?"), 0, ""])
        if tag == "li" and self.tasks and self.inside("ul", "ac") and self.inside("details", "spec"):
            self.tasks[-1][1] += 1
        if "st" in cls and tag == "span":
            self.badge = [cls, ""]
        if "ty" in cls and tag == "span":
            self.ty = ""
        if tag not in VOID:
            self.stack.append((tag, cls, a))

    def handle_endtag(self, tag):
        while self.stack:
            t, cls, _ = self.stack.pop()
            if t == "span" and "st" in cls and self.badge:
                self.check_badge()
            if t == "span" and "ty" in cls and self.ty is not None:
                if self.tasks and self.inside("details", "spec") and not self.tasks[-1][2]:
                    self.tasks[-1][2] = self.ty
                self.ty = None
            if t == tag:
                break

    def handle_data(self, data):
        if self.badge:
            self.badge[1] += data
        if self.ty is not None:
            self.ty += data

    def check_badge(self):
        cls, text = self.badge
        self.badge = None
        kind = [c for c in cls if c.startswith("st-")]
        if len(kind) != 1 or kind[0] not in STATUS:
            problems.append(f"status: badge with class {' '.join(cls)}")
        elif text.strip() != STATUS[kind[0]]:
            problems.append(f"status: {kind[0]} shows '{text.strip()}'")


problems = []


def main(argv):
    if len(argv) != 2:
        print(__doc__.split("\n\n")[1])
        return 2
    page = Page()
    with open(argv[1], encoding="utf-8") as f:
        page.feed(f.read())
    for x in sorted(set(page.anchors) - page.ids):
        problems.append(f"anchor: #{x} has no id")
    for url in sorted(set(page.links) - page.refs):
        problems.append(f"ref: {url} is not in References")
    for tid, count, _ in page.tasks:
        if count == 0:
            problems.append(f"criteria: {tid} has no acceptance criteria")
    if page.tasks and "QA" not in page.tasks[-1][2]:
        problems.append(f"tests: the last task {page.tasks[-1][0]} is not type QA")
    print("\n".join(problems) if problems else "OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
