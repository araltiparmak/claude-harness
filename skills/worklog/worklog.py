#!/usr/bin/env python3
"""Measures how you work with Claude Code and what the work was: sessions sorted into Jira tickets, pull requests
and reviews, with time, cost and tips. Everything stays on this computer.

  worklog.py report [period]
      Updates the ledger from the transcripts still on disk, writes <DEV_DIR>/worklog-data/report.html, opens it and
      prints the headline. It never publishes the page: /worklog share has Claude publish it as an Artifact.
      period: empty for this month, week (Monday to today), last-month, or a first day YYYY-MM-DD.
  worklog.py prepare [period] [--all]          prints, as compact JSON, what /worklog needs: the sessions the
                                               rules gave no ticket and map has not seen, the period's tickets
                                               (with their pull request and session titles only when a note is
                                               due), and the other Jira issues assigned to you and updated;
                                               --all offers the sessions map skipped too. With no note due and
                                               no session to map, it writes the report instead
  worklog.py map SESSION KEY [SESSION KEY...]  saves a ticket for a session (its id, or the start of it) the
                                               rules gave none; KEY - marks a session as seen with no ticket, so
                                               prepare offers it no more
  worklog.py note KEY TEXT [KEY TEXT...]       saves a one-line outcome for a ticket, shown under its name
  worklog.py parent CHILD PARENT [...]         saves the parent of a ticket that Jira does not give, so the
                                               child's work shows in the parent's box
  worklog.py context [DAYS]                    lists every skill, plugin and MCP server that loads into a session:
                                               its tokens, its uses in the last DAYS days (90) and what turns
                                               off the unused ones
  worklog.py setup                             asks for the Jira site, login and ticket prefixes (it finds them
                                               from your Jira issues), writes the settings, offers to add the
                                               SessionEnd hook, then runs check; run it in a terminal
  worklog.py check                             checks the setup: settings, hook, ledger, git, gh and Jira
  worklog.py record                            the SessionEnd hook: adds the session on stdin to the ledger

Settings: ~/.config/worklog.json over the defaults in settings.json; models and prices: models.json; README.md
describes both. Data: <DEV_DIR>/worklog-data; store.py lists its files.

This file holds the commands only. tickets.py sorts the sessions into tickets, habits.py gives the measures and
tips, usage.py what the sessions used, page.py writes the HTML, ledger.py reads transcripts, github.py and jira.py
fetch pull requests and issues, inventory.py finds what loads into every session, context.py writes the table of
context, and configure.py runs setup and check.
"""
import hashlib
import json
import os
import sys
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import configure
import context
import github
import habits
import jira
import ledger
import page
import store
import tickets
import usage
from ledger import cost, repo_of
from settings import DATA, FILE

NOTE_FROM = 5.0  # a ticket that cost less gets no note unless a session was just mapped to it
PROMPT_CHARS = 150  # the first characters of a session's prompt that prepare prints


def period(arg):
    """(first day, last day) as YYYY-MM-DD: this month by default, this week for 'week', the month before for
    'last-month', or from a given day to today."""
    today = date.today()
    if arg == "week":
        return str(today - timedelta(days=today.weekday())), str(today)
    if arg == "last-month":
        last = today.replace(day=1) - timedelta(days=1)
        return str(last.replace(day=1)), str(last)
    try:
        first = date.fromisoformat(arg) if arg else today.replace(day=1)
    except ValueError:  # not a day, such as november or 2026-02-30
        sys.exit(f"period must be empty, week, last-month or YYYY-MM-DD, not {arg}")
    return str(first), str(today)


def period_of(args):
    """The period of a command: its first argument that is not a flag."""
    return period(next((a for a in args if not a.startswith("--")), ""))


# ---- report

def collect(since, until, reuse=False):
    """Everything the page shows: tickets.collect, then the measures, tips and usage of the same sessions."""
    return measured(tickets.collect(since, until, reuse))


def measured(data):
    """Adds what the page shows about the sessions to the data of tickets.collect."""
    m = habits.measures(data["rows"])
    data.update(measures=m, tips=habits.tips(m), usage=usage.usage_of(data["rows"]))
    return data


def report(args):
    write_page(collect(*period_of(args), reuse=True))


def write_page(data):
    """Writes the page, opens it and prints the headline."""
    view = page.Page(data)
    shown = sum(g["cost"] for g in view.groups.values())
    if abs(shown - data["total"]) > 0.01:  # a session left off the page is a bug
        sys.exit(f"the page shows ${shown:.2f} but the sessions cost ${data['total']:.2f}")
    file = view.write(DATA / "report.html")
    print(f"{data['since']} to {data['until']}: " + ", ".join(f"{n} {label}" for n, label in view.headline()))
    print(f"All {data['sessions']} sessions are on the page"
          + (f"; exclude_repos left out ${data['excluded']:.2f}" if data["excluded"] else ""))
    if data["tips"]:
        print(f"Top tip: {data['tips'][0][0]} {data['tips'][0][1]}")
    print(f"Page: {file}")
    webbrowser.open(file.as_uri())


# ---- prepare

def prepare(args):
    """What /worklog needs, as compact JSON. sessions: the sessions in Other work that map has not seen (with
    --all, also those map skipped), with a short prompt. in_progress: per day of those sessions, the Jira issues you
    had in progress. tickets: the period's tickets with their children (note_item). assigned: the other Jira issues
    assigned to you and updated in the period, which a session may also be mapped to. With no note due and no session
    to map, or no ticket to map one to, there is nothing to decide: it writes the report instead."""
    since, until = period_of(args)
    data = tickets.collect(since, until)  # no measures: prepare does not show them
    chosen = {} if "--all" in args else store.saved(store.MAPPED)
    sessions = [r for r in data["unmapped"] if r["id"] not in chosen]
    shown = {w.key for t in data["tickets"] for w in t.works}
    assigned, busy = jira_lists(data["jira"], since, until, sorted({r["day"] for r in sessions}))
    noted, offered = store.saved(store.NOTED), {}
    found = {"sessions": [session_item(r) for r in sessions], "in_progress": busy,
             "tickets": [note_item(t, data["notes"].get(t.key, ""), noted, offered) for t in data["tickets"]],
             "assigned": {key: summary for key, summary in assigned.items() if key not in shown}}
    to_map = sessions and (found["tickets"] or found["assigned"] or busy)
    if not offered and not to_map:
        write_page(measured(data))
        return
    if offered:
        store.save(store.NOTED, offered, say=False)
    print(json.dumps(found, separators=(",", ":"), ensure_ascii=False))


def session_item(r):
    """A session as prepare prints it: the start of its id (session_id), its branches only when they are not a
    default branch, its title when it has one, and a short prompt."""
    return {"id": r["id"][:8], "date": r["day"], "repo": repo_of(r), "cost": round(cost(r), 2),
            **({"branches": r["branches"]} if set(r["branches"]) - github.DEFAULT_BRANCHES else {}),
            **({"title": r["title"]} if r["title"] else {}),
            "prompt": short(r["prompt"])}


def note_item(t, note, noted, offered):
    """A ticket as prepare prints it. A ticket that cost NOTE_FROM or more and has no note, or whose titles changed
    since prepare last offered them (noted), also gets its note, hours, repos, and the pull request and session
    titles to write the note from; their hash goes into offered."""
    item = {"key": t.key, "summary": t.own.summary, "cost": round(t.cost, 2)}
    if t.subs:
        item["children"] = {w.key: w.summary for w in t.subs.values()}
    prs = [pr["title"] for w in t.works for pr in w.prs]
    titles = list(dict.fromkeys(title for w in t.works for title in w.titles if title))
    seen = hashlib.sha1(json.dumps([prs, titles]).encode()).hexdigest()[:12]
    if t.cost >= NOTE_FROM and not (note and noted.get(t.key) == seen):
        item.update(note=note, hours=round(t.minutes / 60, 1), repos=list(t.repos), pull_requests=prs,
                    sessions=titles)
        offered[t.key] = seen
    return item


def short(text):
    """The first PROMPT_CHARS characters of a prompt, on one line."""
    text = " ".join((text or "").split())
    return text if len(text) <= PROMPT_CHARS else text[:PROMPT_CHARS - 1] + "~"


def jira_lists(issues, since, until, days):
    """({key: summary} of the issues assigned to you and updated in the period, {day: {key: summary}} of those in
    progress on each day that had any), from Jira searches that run at the same time. A past day's list is kept in
    in_progress.json, since it does not change."""
    cache, today = store.saved(store.BUSY), str(date.today())
    ask = [d for d in days if d not in cache or d >= today]
    with ThreadPoolExecutor(8) as pool:
        updated = pool.submit(issues.ask, jira.updated, since, until)
        found = dict(zip(ask, pool.map(lambda d: issues.ask(jira.in_progress, d), ask)))
    fresh = {d: mappable(v) for d, v in found.items() if v is not None}  # None: Jira did not answer
    keep = {d: v for d, v in fresh.items() if d < today}
    if keep:
        store.save(store.BUSY, keep, say=False)
    busy = {d: fresh.get(d, cache.get(d)) for d in days}
    return mappable(updated.result()), {d: issues for d, issues in busy.items() if issues}


def mappable(issues):
    """{key: summary} of the issues whose keys map accepts (under jira_prefixes); a Jira search can return other
    projects' too."""
    return {key: (issue["summary"] if isinstance(issue, dict) else issue)
            for key, issue in (issues or {}).items() if tickets.KEY.fullmatch(key)}


# ---- map, note, parent

def checked(key, skip=False):
    """A ticket key in upper case, or with skip also store.SKIP; one outside jira_prefixes stops the script."""
    if skip and key == store.SKIP:
        return key
    if not tickets.KEY.fullmatch(key.upper()):
        sys.exit(f"{key} does not match jira_prefixes in {FILE}")
    return key.upper()


def session_id(start):
    """The full id of the session prepare showed by the start of its id; none or several stop the script."""
    with ledger.LEDGER.open() as rows:
        found = {i for i in (json.loads(row)["id"] for row in rows) if i.startswith(start)}
    if len(found) != 1:
        sys.exit(f"{len(found)} sessions start with {start}")
    return found.pop()


def pairs(args, usage_line):
    if not args or len(args) % 2:
        sys.exit(f"usage: worklog.py {usage_line}")
    return list(zip(args[::2], args[1::2]))


def save_tickets(args):
    found = pairs(args, "map SESSION KEY [SESSION KEY...]")
    store.save(store.MAPPED, {session_id(start): checked(key, skip=True) for start, key in found})


def save_notes(args):
    store.save(store.NOTES, {checked(key): text for key, text in pairs(args, "note KEY TEXT [KEY TEXT...]")})


def save_parents(args):
    found = pairs(args, "parent CHILD PARENT [CHILD PARENT...]")
    store.save(store.PARENTS, {checked(c): checked(p) for c, p in found if c.upper() != p.upper()})


# ---- context, record

def show_context(args):
    """Prints context.py's table of what loads into sessions, with the uses of every session (exclude_repos too)
    that started in the last DAYS days."""
    if len(args) > 1 or (args and not args[0].isdigit()):
        sys.exit("usage: worklog.py context [DAYS]")
    days = int(args[0]) if args else context.UNUSED_DAYS
    print(context.table(context.rows(*usage.uses_of(usage.recent(ledger.refresh(), days))), days))


def record(_):
    """The SessionEnd hook, which Claude Code gives very little time: the reading runs detached (macOS, Linux)."""
    path = json.load(sys.stdin).get("transcript_path")
    if path and Path(path).exists() and os.fork() == 0:
        os.setsid()
        ledger.record(Path(path))


COMMANDS = {
    "report": report, "prepare": prepare, "map": save_tickets, "note": save_notes, "parent": save_parents,
    "context": show_context, "check": lambda _: configure.check(), "record": record,
    "setup": lambda _: configure.setup(os.path.abspath(__file__)),  # keeps the link it runs through, for the hook
}


def main():
    command = COMMANDS.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if not command:
        sys.exit(__doc__)
    command(sys.argv[2:])


if __name__ == "__main__":
    main()
