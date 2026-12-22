"""The HTML page of a report, from the data worklog.collect returns (tickets.collect, with measures and usage).

Page(data) is the whole page: the work with time and cost, then what the sessions say about how you use Claude
(tips, measures, the most expensive sessions, tokens, context, misc). /worklog share publishes this same page.
"""
import html
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from string import Template

from context import UNUSED_DAYS
from ledger import BIG_CONTEXT, IDLE, MODELS, SENT, cost, repo_of
from settings import settings

JIRA_URL = settings["jira_url"]
TEMPLATE = Path(__file__).resolve().parent / "report.html"
FOLD = 5  # a list of pull requests longer than this folds the rest
SMALL = 5.0  # USD; tickets that cost less share one box
MODEL_SLOTS = {m["name"]: m["colour"] for m in MODELS.values() if "colour" in m}  # from models.json; others grey
STATUS = {"merged": ("✓", "Merged"), "closed": ("✕", "Closed, not merged"), "open": ("○", "Open"),
          "draft": ("○", "Draft")}  # a pull request's status: its mark, then its words
REVIEW_ORDER = ["draft", "open", "closed", "merged"]  # code reviews: still moving first, done last


# ---- plain helpers

def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def day(stamp):
    """2026-10-09 as 9 Oct 2026."""
    d = date.fromisoformat(str(stamp)[:10])
    return f"{d.day} {d:%b %Y}"


def hours(minutes):
    """Active minutes as hours, '-' for none."""
    if not minutes:
        return "-"
    return "<0.1h" if minutes < 6 else f"{minutes / 60:.1f}h"


def worked_on(days):
    """'10 Nov to 14 Nov, 2 days'; the year is in the page's period."""
    if not days:
        return "-"
    days = sorted(days)
    span = " to ".join(dict.fromkeys(day(d).rsplit(" ", 1)[0] for d in (days[0], days[-1])))
    return f"{span}, {plural(len(days), 'day')}"


def paid(usd):
    """Whether a cost is worth showing: under half a cent rounds to nothing."""
    return usd >= 0.005


def money(usd):
    """Dollars, or '-' for nothing, so a ticket without sessions does not read as no effort."""
    return f"${usd:,.2f}" if paid(usd) else "-"


def pct(share):
    return "-" if share is None else f"{share:.0%}"


def amount(n):
    """1234567 as 1.2M, 45678 as 46k."""
    if n >= 1e6:
        return f"{n / 1e6:.1f}M"
    return f"{n / 1e3:.0f}k" if n >= 1e3 else str(n)


def tag(name, text, **attrs):
    """One HTML element. Text is escaped; pass a list for content that is already HTML."""
    inner = "".join(text) if isinstance(text, list) else html.escape(str(text))
    shown = "".join(' %s="%s"' % (k.strip("_"), html.escape(str(v))) for k, v in attrs.items())
    return f"<{name}{shown}>{inner}</{name}>"


def dot(slot):
    """The colour mark of an overview group; slot 1-8 is a palette colour, 0 is grey."""
    return tag("span", "", class_=f"dot c{slot}")


def status_cell(name):
    return [tag("span", " ".join(STATUS[name]), class_=f"status {name}")]


def jira_link(key):
    return f"{JIRA_URL.rstrip('/')}/browse/{key}" if JIRA_URL and key else ""


def pr_links(prs):
    """Each pull request as 'repo#123 status', one per line."""
    links = [tag("a", f"{pr['repo']}#{pr['url'].rsplit('/', 1)[-1]}", href=pr["url"], title=pr["title"])
             + " " + tag("span", STATUS[pr["status"]][0], class_=f"status {pr['status']}",
                         title=STATUS[pr["status"]][1]) for pr in prs]
    if len(links) <= FOLD:
        return ["<br>".join(links)] if links else "-"
    rest = tag("details", [tag("summary", f"{len(links) - FOLD} more"), "<br>".join(links[FOLD:])])
    return ["<br>".join(links[:FOLD]) + rest]


def repos(tickets):
    """The repos the tickets touched, those of the most expensive ticket first, as one line."""
    found = {r: None for t in sorted(tickets, key=lambda t: -t.cost) for r in t.repos}
    return ", ".join(found) or "-"


def ticket_cell(key, summary, mapped):
    """A ticket's link, with its summary and how many of its sessions came from map in the small print."""
    return key, jira_link(key), summary + (f" · {plural(mapped, 'session')} mapped by /worklog" if mapped else "")


def bar_cell(shown, value, top):
    """A table cell: what is shown, over a bar as long as value is against top."""
    bar = tag("span", "", class_="c1", style=f"width:{value / max(top, 0.01) * 100:.1f}%")
    return [html.escape(str(shown)) + tag("div", [bar], class_="bar")]


def most_used(counts):
    """{name: [uses, sessions]} as (name, [uses, sessions]) pairs, most used first, then by name."""
    return sorted(counts.items(), key=lambda item: (-item[1][0], item[0]))


# ---- charts: inline SVG in the page's colours

def svg(width, height, marks, label):
    return tag("div", [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(label)}">'
                       + "".join(marks) + "</svg>"], class_="chart")


def mark(kind, title, slot, **attrs):
    """One SVG shape in a palette colour, with a tooltip."""
    shown = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<{kind} class="c{slot}"{shown}><title>{html.escape(title)}</title></{kind}>'


def text(x, y, words, anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}">{html.escape(str(words))}</text>'


def daily_chart(daily, since, until):
    """Cost per day as columns, one segment per model, 2px apart."""
    first, last = date.fromisoformat(since), date.fromisoformat(until)
    days = [str(first + timedelta(n)) for n in range((last - first).days + 1)]
    models = sorted({m for d in daily.values() for m, usd in d.items() if paid(usd)},
                    key=lambda m: (MODEL_SLOTS.get(m, 99), m))
    top = max([sum(d.values()) for d in daily.values()] + [0.01])
    w, h, left, base = 720, 180, 44, 156
    step = (w - left) / len(days)
    marks = [f'<line class="grid" x1="{left}" x2="{w}" y1="{base - 140}" y2="{base - 140}"/>',
             f'<line class="axis" x1="{left}" x2="{w}" y1="{base}" y2="{base}"/>',
             text(left - 6, base - 136, money(top), "end"), text(left - 6, base, "$0", "end")]
    for i, d in enumerate(days):
        y = base
        for m in models:
            usd = daily.get(d, {}).get(m, 0)
            if paid(usd):
                height = max(usd / top * 140 - 2, 1)
                y -= height + 2
                marks.append(mark("rect", f"{day(d)}, {m}: {money(usd)}", MODEL_SLOTS.get(m, 0),
                                  x=f"{left + i * step + 1:.1f}", y=f"{y + 2:.1f}", width=f"{max(step - 2, 1):.1f}",
                                  height=f"{height:.1f}", rx=2))
        if i in (0, len(days) // 2, len(days) - 1):
            marks.append(text(f"{left + i * step + step / 2:.1f}", base + 18, day(d).rsplit(" ", 1)[0], "middle"))
    legend = tag("ul", [tag("li", [dot(MODEL_SLOTS.get(m, 0)) + html.escape(m)]) for m in models], class_="legend")
    return legend + svg(w, h + 4, marks, "Cost per day by model")


def peaks_chart(peaks):
    """The peak context of each session, in order, with the BIG_CONTEXT line."""
    top = max([p for _, p, _ in peaks] + [BIG_CONTEXT * 1.2])
    w, h, left, base = 720, 150, 44, 130
    step = (w - left - 12) / max(len(peaks) - 1, 1)
    y = base - BIG_CONTEXT / top * 120
    marks = [f'<line class="axis" x1="{left}" x2="{w}" y1="{base}" y2="{base}"/>',
             f'<line class="limit" x1="{left}" x2="{w}" y1="{y:.1f}" y2="{y:.1f}"/>',
             text(left - 6, y + 4, f"{BIG_CONTEXT // 1000}k", "end"), text(left - 6, base, "0", "end"),
             text(left - 6, base - 116, f"{top / 1000:.0f}k", "end")]
    marks += [mark("circle", f"{day(d)}: {p / 1000:.0f}k, {t}", 1, cx=f"{left + 6 + i * step:.1f}",
                   cy=f"{base - p / top * 120:.1f}", r=4) for i, (d, p, t) in enumerate(peaks)]
    return svg(w, h, marks, "Peak context per session")


# ---- the page

class Page:
    """One report page: the work with time and cost, and every Using Claude section."""

    def __init__(self, data):
        self.data = data
        self.groups = self.grouped()

    # -- building blocks

    def grid(self, head, rows, classes=None):
        """An HTML table. A cell that is a (text, url, small print) tuple becomes a link (when there is a url)
        with a line under it."""

        def cell(c):
            if not isinstance(c, tuple):
                return tag("td", c)
            words, url, small = c
            return tag("td", [tag("a", words, href=url) if url else html.escape(words)]
                       + ([tag("small", small)] if small else []))
        return tag("div", [tag("table", [tag("tr", [tag("th", h) for h in head])] + [
            tag("tr", [cell(c) for c in row], **({"class_": cls} if cls else {}))
            for row, cls in zip(rows, classes or [""] * len(rows))])], class_="scroll")

    def section(self, title, intro, *parts, usd=None, slot=None):
        """A boxed section with its cost at the right of the title."""
        total = money(usd) if usd and paid(usd) else ""
        name = [(dot(slot) if slot is not None else "") + (title[0] if isinstance(title, list) else html.escape(title))]
        head = tag("div", [tag("h2", name)] + ([tag("span", total, class_="total")] if total else []), class_="head")
        return tag("section", [head] + ([tag("p", intro, class_="intro")] if intro else []) + list(parts),
                   class_="box")

    def model_split(self, models):
        """'Opus $4.10 (80%), Sonnet $1.02 (20%)', the most used first."""
        total = sum(models.values())
        if not paid(total):
            return "-"
        parts = sorted(((m, usd) for m, usd in models.items() if paid(usd)), key=lambda item: -item[1])
        return ", ".join(f"{m} {money(usd)} ({usd / total:.0%})" for m, usd in parts)

    # -- the work

    def grouped(self):
        """The overview's rows, keyed by id: tickets, reviews, tooling and other work, each with the cost
        and time of its parts (tickets, the reviews, a repo's tooling or other work), which add up to the total, and
        a colour slot. A group with no parts is left out."""
        d = self.data
        tickets, reviews = d["tickets"], d["reviews"]
        tooling, other = d["tooling"], d["other"]  # {repo: Work}

        def by_cost(works):
            """The repos of {repo: Work}, the most expensive first."""
            return ", ".join(sorted(works, key=lambda repo: -works[repo].cost))
        rows = [("tickets", "Tickets", len(tickets), repos(tickets), tickets),
                ("reviews", "Code reviews", "-", "-", [reviews] if d["prs"]["reviewed"] or paid(reviews.cost) else []),
                ("tooling", "Tooling", "-", by_cost(tooling), list(tooling.values())),
                ("other", "Other work", "-", by_cost(other), list(other.values()))]
        found = {gid: {"name": name, "tickets": n, "repos": r, "cost": sum(p.cost for p in parts),
                       "minutes": sum(p.minutes for p in parts)}
                 for gid, name, n, r, parts in rows if parts}
        for i, g in enumerate(found.values(), 1):
            g["slot"] = i  # palette colours in a fixed order
        return found

    def headline(self):
        """The headline numbers as (number, label), outcomes first; one with nothing behind it is left out."""
        d = self.data
        prs, tickets = d["prs"], d["tickets"]

        def s(n):
            return "" if n == 1 else "s"
        merged, reviewed = sum(pr["status"] == "merged" for pr in prs["opened"]), len(prs["reviewed"])
        touched = {t.key for t in tickets}  # reviews for others do not count
        tiles = [(len(touched), f"ticket{s(len(touched))} worked on", touched),
                 (merged, f"pull request{s(merged)} merged, of {len(prs['opened'])} opened", prs["opened"]),
                 (reviewed, f"pull request{s(reviewed)} reviewed", reviewed)]
        tiles = [(number, label) for number, label, behind in tiles if behind]
        if d["minutes"]:
            part = ("" if d["timed"] == d["sessions"]
                    else f", from the {d['timed']} of {d['sessions']} sessions that recorded it")
            tiles.append((hours(d["minutes"]), "of active time in Claude Code" + part))
        guessed = sum(d["guessed"].values())
        part = (f", {money(guessed)} of it guessed: models.json has no prices for {', '.join(sorted(d['guessed']))}"
                if paid(guessed) else "")
        tiles.append((money(d["total"]), "at API list prices" + part))
        return tiles

    def overview(self):
        """The groups as a table, after a bar and legend that split the cost between them."""
        rows = list(self.groups.values())
        top, total = max([g["cost"] for g in rows] + [0.01]), sum(g["cost"] for g in rows) or 0.01

        def share(g):
            if not g["cost"]:
                return "-"
            part = g["cost"] / total
            return "<1%" if part < 0.005 else f"{part:.0%}"

        def spend(g):
            bar = tag("div", [tag("span", "", class_=f"c{g['slot']}", style=f"width:{g['cost'] / top * 100:.1f}%")],
                      class_="bar")
            return [html.escape(money(g["cost"])) + bar]
        shown = [g for g in rows if paid(g["cost"])]
        split = tag("div", [tag("span", "", class_=f"c{g['slot']}", style=f"flex-grow:{g['cost'] / total:.4f}",
                                title=f"{g['name']}: {share(g)}") for g in shown], class_="split")
        legend = tag("ul", [tag("li", [dot(g["slot"]) + html.escape(g["name"]) + " " + tag("strong", share(g))])
                            for g in shown], class_="legend")
        head = ["Group", "Tickets", "Repos/Folders", "Time", "Share", "Cost"]
        body = [[[dot(g["slot"]) + html.escape(g["name"])], g["tickets"], g["repos"], hours(g["minutes"]), share(g),
                 spend(g)] for g in rows]
        intro = "Where the work went, by kind. A share is the group's part of the session cost."
        return self.section("Overview", intro, split + legend + self.grid(head, body))

    def ticket_boxes(self, tickets, slot, name):
        """One box per ticket, the most expensive first, then one box for the tickets that cost less than SMALL."""
        typed = any(w.type for t in tickets for w in t.works)
        head = ["Ticket"] + (["Type"] if typed else []) + ["Worked on", "Pull requests", "Models", "Time", "Cost"]
        ranked = sorted(tickets, key=lambda t: -t.cost)
        small = [t for t in ranked if t.cost < SMALL]
        boxes = [self.ticket_box(t, head, typed, slot) for t in ranked if t.cost >= SMALL]
        if small:
            boxes.append(self.small_box(small, head, typed, slot, name))
        return boxes

    def ticket_box(self, t, head, typed, slot):
        """A ticket's box: its note first in the intro, then a table with the ticket's own work and each child ticket,
        indented, with its own time and cost."""
        notes = self.data["notes"]
        rows = [[ticket_cell(w.key, w.summary, w.mapped)] + ([w.type or "-"] if typed else [])
                + [worked_on(w.days), pr_links(w.prs), self.model_split(w.models), hours(w.minutes), money(w.cost)]
                for w in t.works]
        label = f"{t.key} {t.own.summary}".strip()
        title = [tag("a", label, href=jira_link(t.key))] if JIRA_URL else label
        titles = list(dict.fromkeys(pr["title"] for w in t.works for pr in w.prs))
        intro = notes[t.key] + " " if t.key in notes else ""
        names = list(t.repos)
        intro += (f"Repos: {', '.join(names[:3])}" + (f" and {len(names) - 3} more" if len(names) > 3 else "") + "."
                  if names else "")
        intro += f" Pull requests: {'; '.join(titles)}." if 0 < len(titles) <= FOLD else ""
        return self.section(title, intro.strip(), self.grid(head, rows, [""] + ["sub"] * len(t.subs)),
                            usd=t.cost, slot=slot)

    def small_box(self, small, head, typed, slot, name):
        """The tickets that cost less than SMALL in one box, a row each with its child tickets included and its note in
        the small print."""
        notes = self.data["notes"]
        rows = []
        for t in small:
            models = defaultdict(float)
            for w in t.works:
                for model, usd in w.models.items():
                    models[model] += usd
            summary = ". ".join(filter(None, [t.own.summary, notes.get(t.key, "")]))  # a refused ticket has no summary
            rows.append([ticket_cell(t.key, summary, sum(w.mapped for w in t.works))]
                        + ([t.own.type or "-"] if typed else [])
                        + [worked_on(set().union(*(w.days for w in t.works))),
                           pr_links([pr for w in t.works for pr in w.prs]), self.model_split(models),
                           hours(t.minutes), money(t.cost)])
        intro = f"{plural(len(small), name[:-1])} that cost less than {money(SMALL)} each, child tickets included."
        return self.section(f"Smaller {name}", intro, self.grid(head, rows), usd=sum(t.cost for t in small),
                            slot=slot)

    def work(self):
        """The overview, then the ticket boxes, pull requests without a ticket, tooling, other work and code
        reviews."""
        d, g = self.data, self.groups
        prs = d["prs"]

        def boxed(gid, title, intro, *parts):
            return self.section(title, intro, *parts, usd=g[gid]["cost"], slot=g[gid]["slot"])

        def by_repo(works):
            return self.grid(["Repo", "Worked on", "Time", "Cost"],
                             [[repo, worked_on(o.days), hours(o.minutes), money(o.cost)]
                              for repo, o in sorted(works.items(), key=lambda item: -item[1].cost)])
        body = [self.overview()]
        if d["tickets"]:
            body += self.ticket_boxes(d["tickets"], g["tickets"]["slot"], "tickets")
        without_ticket = [pr for pr in prs["opened"] if not pr["ticket"]]
        if without_ticket:
            table = self.grid(["Opened", "Pull request", "Status"],
                              [[day(pr["date"]), (pr["title"], pr["url"], pr["repo"]), status_cell(pr["status"])]
                               for pr in without_ticket])
            if len(without_ticket) > FOLD:  # a long list starts folded
                table = tag("details", [tag("summary", f"Show all {len(without_ticket)}"), table])
            body.append(self.section("Pull requests without a ticket", "", table))
        if d["tooling"]:
            body.append(boxed("tooling", "Tooling", "Sessions in the repos of your own tools (tooling_repos) with no "
                              "Jira ticket behind them, by repo.", by_repo(d["tooling"])))
        if d["other"]:
            body.append(boxed("other", "Other work", "Sessions with no Jira ticket or review behind them, by repo.",
                              by_repo(d["other"])))
        if "reviews" in g:
            intro = ("Pull requests by teammates that you reviewed." if prs["reviewed"]
                     else "GitHub listed no reviews in the period.")
            body.append(boxed("reviews", "Code reviews", intro, *self.review_groups(prs["reviewed"])))
        return body

    # -- how you use Claude (your page only)

    def using_claude(self):
        """Tips, then the measures, then the most expensive sessions: what to change, and where to look."""
        d = self.data
        m = d["measures"]
        merged = sum(pr["status"] == "merged" for pr in d["prs"]["opened"])
        worked = d["tickets"]
        self.advice = (tag("ul", [tag("li", [tag("strong", found) + " " + html.escape(todo)]) for found, todo in d["tips"]],
                      class_="tips") if d["tips"] else
                  tag("p", "Every measure is within its line. Nothing to change this period.", class_="intro"))
        rows = [["Sessions", m["sessions"]],
                ["Cache hit rate (cache reads / all input)", pct(m["cache_hit"])],
                [f"Share of cost in sessions past {BIG_CONTEXT // 1000}k context", pct(m["big"])],
                ["Share of cost in sessions that changed nothing", pct(m["idle"])],
                ["Prompts per session", f"{m['prompts']:.1f}" if m["prompts"] is not None else "-"],
                ["Prompts per merged pull request",
                 f"{m['prompts'] * m['rated'] / merged:.0f}" if m["prompts"] is not None and merged else "-"],
                ["Sessions compacted", m["compacted"]],
                ["Replies with more than 200k context", pct(m["late"])],
                ["Sessions with a break over an hour", m["paused"]],
                ["Sessions that changed model", m["switched"]],
                ["Lines added / deleted by edits", f"{m['lines'][0]:,} / {m['lines'][1]:,}"]]
        minor = [["Cost per merged pull request", money(m["cost"] / merged) if merged else "-"],
                 ["Cost per ticket", money(sum(t.cost for t in worked) / len(worked)) if worked else "-"],
                 ["Share of cost in subagents", pct(m["subagents"])],
                 ["Sessions you interrupted", pct(m["interrupted"])],
                 ["Output tokens per prompt", f"{m['out_per_prompt']:,.0f}" if m["out_per_prompt"] else "-"]]
        top_rows = [[day(r["day"]), (r["title"] or r["prompt"][:80] or "(no title)", "", repo_of(r)),
                     amount(r["context"]["peak"]) if "context" in r else "-",
                     r.get("prompts", "-"), r.get("interrupts", "-"), r.get("errors", "-"), money(cost(r))]
                    for r in m["top"]]
        top_head = ["Date", "Session", "Peak context", "Prompts", "Interrupts", "Failed tools", "Cost"]
        top = self.grid(top_head, top_rows[:FOLD])
        if len(top_rows) > FOLD:
            top += tag("details", [tag("summary", f"Show the other {len(top_rows) - FOLD}"),
                                   self.grid(top_head, top_rows[FOLD:])])
        intro = ("From your sessions alone, for your own learning. Rows recorded before a measure was kept do not "
                 "count for it.")
        return self.section("Using Claude well", intro,
                            tag("h3", "Measures"), self.grid(["Measure", "This period"], rows),
                            tag("details", [tag("summary", "Less important measures"),
                                            self.grid(["Measure", "This period"], minor)]),
                            tag("h3", f"The {len(m['top'])} most expensive sessions"), top)

    def suggestions(self):
        """What to try, from the tips, in a box of its own."""
        return self.section("Suggestions", "What to change first, from the measures below.", self.advice)

    def tokens_and_context(self):
        """Context sizes with the peak of each session, tokens per model, and cost per day."""
        d = self.data
        m, usage = d["measures"], d["usage"]
        c = m["context"]

        def k(n):
            return f"{n / 1000:.0f}k"
        models = sorted(m["tokens"].items(), key=lambda item: (MODEL_SLOTS.get(item[0], 99), item[0]))
        return self.section(
            "Tokens and context", f"Context is what each reply re-reads: {c['sessions']} sessions recorded it.",
            self.grid(["Average per reply", "Average peak per session", "Largest peak",
                       f"Sessions past {k(BIG_CONTEXT)}"], [[k(c["avg"]), k(c["peak_avg"]), k(c["peak"]), c["big"]]]),
            *([tag("h3", "Peak context per session"), peaks_chart(usage["peaks"])] if usage["peaks"] else []),
            tag("h3", "Tokens per model"),
            self.grid(["Model", "Input", "Output", "Cache read", "Cache write", "Cache hit rate"],
                      [[[dot(MODEL_SLOTS.get(name, 0)) + html.escape(name)], amount(t["in"]), amount(t["out"]),
                        amount(t["read"]), amount(t["write"]), pct(t["read"] / max(sum(t[x] for x in SENT), 1))]
                       for name, t in models]),
            tag("h3", "Cost per day by model"), daily_chart(usage["daily"], d["since"], d["until"]))

    def review_groups(self, reviewed):
        """The reviewed pull requests in one collapsible group per status: draft, open, closed, then merged, each
        by date. Merged, the long finished list, starts folded."""
        groups = []
        for status in REVIEW_ORDER:
            group = [pr for pr in reviewed if pr["status"] == status]
            if group:
                head = tag("summary", status_cell(status) + [tag("span", f" {len(group)}", class_="count")])
                table = self.grid(["Reviewed", "Pull request"],
                                  [[day(pr["date"]), (pr["title"], pr["url"], f"{pr['repo']} · {pr['author']}")]
                                   for pr in group])
                groups.append(tag("details", [head, table], **({} if status == "merged" else {"open": "open"})))
        return groups

    def misc(self):
        """The skills, MCP servers and subagents the sessions used, most used first; then what loaded into the
        sessions but was not used in the last UNUSED_DAYS days, with what it cost, the total at the right of the
        title."""
        usage = self.data["usage"]
        parts = []
        for kind, head in {"skill": "Skill", "mcp": "MCP server", "agent": "Subagent"}.items():
            if usage.get(kind):
                rows = most_used(usage[kind])
                parts.append(self.grid([head, "Uses", "Sessions"], [[name, bar_cell(n, n, rows[0][1][0]), sessions]
                                                                     for name, (n, sessions) in rows]))
        unused = usage.get("unused") or []
        total = sum(u["usd"] or 0 for u in unused)
        if unused:
            parts += [tag("h3", "Loaded but not used"),
                      tag("p", f"Not used in the last {UNUSED_DAYS} days: {plural(len(unused), 'item')}, about "
                               f"{money(total)} in this period. Each reply re-reads them, so this is their share of "
                               "what the sessions paid for cached context. /worklog context says how to turn each off.",
                          class_="intro unused"),
                      self.grid(["Item", "Kind", "Tokens per session", "Cost"],
                                [[u["name"], u["kind"], "?" if u["tokens"] is None else amount(u["tokens"]),
                                  "?" if u["usd"] is None else money(u["usd"])] for u in unused])]
        intro = "Skills, MCP servers and subagents the sessions used, most used first, and what loaded unused."
        fold = tag("details", [tag("summary", "Show misc"), *parts])
        return self.section("Misc", intro, fold, usd=total) if parts else ""

    def write(self, file):
        d = self.data
        body = [tag("header", [tag("h1", "Work summary"),
                               tag("p", f"{day(d['since'])} to {day(d['until'])}", class_="period")]),
                tag("div", [tag("div", [tag("strong", n), tag("span", label)], class_="tile")
                            for n, label in self.headline()], class_="tiles")]
        measures = self.using_claude()  # builds self.advice
        body += [self.suggestions(), measures, *self.work(), self.tokens_and_context(), self.misc()]
        body.append(tag("footer", "Sources: Jira, GitHub and the records Claude Code keeps on this computer. "
                        f"Time is active time in sessions: a gap over {IDLE} minutes counts as a break, and sessions "
                        "that ran side by side add up. "
                        + "Costs are what the sessions would cost at Claude API list prices. "
                        + f"Generated on {day(date.today())}."))
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(Template(TEMPLATE.read_text()).substitute(
            title=f"Work summary, {day(d['since'])} to {day(d['until'])}", body="\n".join(b for b in body if b)))
        return file
