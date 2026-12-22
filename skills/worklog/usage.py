"""What the sessions used: skills, MCP servers and subagents, cost per day and peak contexts; and the uses that
worklog.py context counts."""
from collections import Counter, defaultdict
from datetime import date, timedelta

import context
import inventory
import ledger
from ledger import models_of


def skills_of(row, installed):
    """A session's skill uses: Skill calls, and slash commands named after an installed or a plugin skill."""
    used = row.get("used", {})
    skills = dict(used.get("skill", {}))
    for skill, n in used.get("command", {}).items():
        if skill in installed or ":" in skill:
            skills[skill] = skills.get(skill, 0) + n
    return skills


def usage_of(rows):
    """What the sessions used, as {kind: {name: [uses, sessions]}} for skills, MCP servers and subagents, cost per
    day per model, and the peak context of each session."""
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
