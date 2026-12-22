"""What the sessions used: skills, MCP servers and subagents, cost per day, peak contexts, and what loaded into
them unused (unused_of), with about what it cost."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import context
import inventory
import ledger
from ledger import BACKGROUND, models_of

RATES = {m["name"]: m["prices"] for m in ledger.MODELS.values()}  # model family: prices per million tokens
DEFAULT_RATES = ledger.MODELS[ledger.PRICING["default_model"]]["prices"]
KINDS = {"account": "claude.ai skill", "plugin": "plugin", "plugin, project": "plugin",
         "plugin, account": "claude.ai plugin", "mcp, claude.ai": "claude.ai connector"}  # others: MCP server, skill


def skills_of(row, installed):
    """A session's skill uses: Skill calls, and slash commands named after an installed or a plugin skill."""
    used = row.get("used", {})
    skills = dict(used.get("skill", {}))
    for skill, n in used.get("command", {}).items():
        if skill in installed or ":" in skill:
            skills[skill] = skills.get(skill, 0) + n
    return skills


def kind_name(item):
    """The kind of a context.Row as the page names it (skill, plugin, MCP server, or its claude.ai variant), with
    the folder it loads in when it loads in one project only."""
    name = KINDS.get(item.kind) or ("MCP server" if item.kind.startswith("mcp") else "skill")
    return f"{name}, in {item.project}" if item.project else name


def loaded_cost(row, tokens):
    """About what tokens loaded into every reply cost in one session: their share of its average context, times
    what the session paid to read and write its cached context. Background calls carry no such context."""
    avg = (row.get("context") or {}).get("avg")
    if not avg or not tokens:
        return 0.0
    paid = 0.0
    for model, t in row.get("tokens_by_model", {}).items():
        if model != BACKGROUND:
            rates = RATES.get(model, DEFAULT_RATES)
            paid += t.get("read", 0) * rates["cache_read"] + t.get("write", 0) * rates["cache_write_1h"]
    return min(tokens / avg, 1.0) * paid / 1e6


def unused_of(rows, loads):
    """What context.py calls unused, as {name, kind, tokens, usd}, the most expensive first. usd covers the period's
    sessions the item loaded into: all of them, or those in its project for a project plugin or local server; None
    when the tokens are not known."""
    found = []
    for item in context.unused(loads):
        project = Path(item.project).expanduser() if item.project else None
        sessions = [r for r in rows if not project or Path(r["cwd"] or "/").is_relative_to(project)]
        usd = None if item.tokens is None else sum(loaded_cost(r, item.tokens) for r in sessions)
        found.append({"name": item.name, "kind": kind_name(item), "tokens": item.tokens, "usd": usd})
    return sorted(found, key=lambda u: (u["usd"] is None, -(u["usd"] or 0), -(u["tokens"] or 0), u["name"]))


def usage_of(rows, loads):
    """What the sessions used, as {kind: {name: [uses, sessions]}} for skills, MCP servers and subagents, cost per
    day per model, the peak context of each session, and what loaded into the sessions unused (unused_of)."""
    installed = {p.name for p in inventory.SKILLS.iterdir() if (p / "SKILL.md").is_file()} \
        if inventory.SKILLS.is_dir() else set()
    found = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    found["daily"] = defaultdict(lambda: defaultdict(float))  # day: {model: cost}
    for r in rows:
        used = r.get("used", {})
        for kind, counts in (("skill", skills_of(r, installed)), ("mcp", used.get("mcp", {})),
                             ("agent", used.get("agent", {}))):
            for item, n in counts.items():
                found[kind][item][0] += n
                found[kind][item][1] += 1
        for model, usd in models_of(r).items():
            found["daily"][r["day"]][model] += usd
    found["peaks"] = [(r["day"], r["context"]["peak"], r["title"] or r["prompt"][:60])
                      for r in rows if "context" in r]
    found["unused"] = unused_of(rows, loads)
    return found


def recent(rows, days=context.UNUSED_DAYS):
    """The sessions that started in the last days days."""
    since = (date.today() - timedelta(days=days)).isoformat()
    return [r for r in rows if ledger.local_day(r["start"]) >= since]


def uses_of(rows):
    """Every use in the sessions under the names inventory counts it by, and the last day of each name: Skill calls
    and slash commands by name (a renamed skill's old name too), subagents by type, MCP servers as mcp:<server>."""
    names, last = Counter(), {}
    for r in rows:
        day = ledger.local_day(r["start"])
        for kind in ("skill", "command", "agent", "mcp"):
            for item, n in r.get("used", {}).get(kind, {}).items():
                name = "mcp:" + item if kind == "mcp" else item
                names[name] += n
                last[name] = max(last.get(name, ""), day)
    return names, last
