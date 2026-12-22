"""The table `worklog.py context` prints: every skill, plugin and MCP server that loads into a session, what it adds
in tokens and how often the sessions used it, unused ones first and the most expensive first.

Tokens and kinds come from inventory.py, uses from the ledger's sessions (usage.uses_of). An item added in the
last NEW_DAYS days is marked new: too young to judge, so it does not count as unused. A project plugin or a local MCP
server loads only in its project's sessions, so the total names it per project. Under the table is what turns each
unused item off, by where it goes. The report's Misc box lists the same unused items.
"""
import os
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Optional

import inventory

MINE = Path(__file__).resolve().parents[2]  # the repo that holds this skill
PRIVATE = Path(os.environ.get("PRIVATE_DIR", inventory.HOME / "dev" / "private-skills")).expanduser().resolve()
ROOTS = ((MINE, "own"), (PRIVATE, "private"))
NEW_DAYS = 14
UNUSED_DAYS = 90  # an item that no session of these days used is unused

# What turns an item of each kind off: where it goes (a key of your user settings, or where to run it), and what.
SKILL, PLUGIN = ("skillOverrides", '"{name}": "off"'), ("enabledPlugins", '"{ref}": false')
OFF = {
    "own": SKILL, "private": SKILL, "external": SKILL, "local": SKILL,
    "account": ("skillOverrides", '"anthropic-skills:{name}": "off"'),  # a built-in skill can share the short name
    "plugin": PLUGIN, "plugin, account": PLUGIN,
    "plugin, project": ("run in {project}", "claude plugin disable {ref} --scope project"),
    "mcp, user": ("run anywhere", "claude mcp remove {name} -s user"),
    "mcp, local": ("run in {project}", "claude mcp remove {name} -s local"),
    "mcp, claude.ai": ("deniedMcpServers", '{{"serverName": "{name}"}}'),
    "mcp, other": ("/plugin (a plugin or a built-in mod brings it), or /mcp per project", "{name}"),
}
HARNESS = ("Settings go in ~/.claude/settings.json; with claude-harness, in claude/settings.json, "
           "then run scripts/update/update.sh.")


class Row(NamedTuple):
    """One line of the table."""
    name: str
    kind: str
    tokens: Optional[int]  # what it adds to every session; None when not measured
    uses: int
    last: str  # the last day it was used; "" for none
    new: bool  # added in the last NEW_DAYS days
    project: str  # the only project it loads in (~/...); "" for every session
    ref: str  # a plugin's id, or the item's name


def added(kind, ref):
    """When an item was added (seconds since the epoch), or None when unknown: a skill by the commit that first
    added its SKILL.md (renames followed), else by the file's creation time; a plugin by its install time. claude.ai
    rewrites synced skills and plugins on every sync, and MCP servers record no date, so those have none."""
    if kind in ("own", "private", "external", "local"):
        return inventory.history(inventory.SKILLS / ref / "SKILL.md")[0]
    if kind in ("plugin", "plugin, project"):
        installs = inventory.load(inventory.PLUGINS / "installed_plugins.json").get("plugins", {}).get(ref, [])
        stamps = [datetime.fromisoformat(i["installedAt"].replace("Z", "+00:00")).timestamp()
                  for i in installs if i.get("installedAt")]
        return min(stamps, default=None)
    return None


def rows(uses, last):
    """A Row per item, from uses (a Counter of usage names) and the last day of each name: unused first, then new,
    then used; the most expensive first within each."""
    young = time.time() - NEW_DAYS * 86400
    found = []
    for item in inventory.items(ROOTS):
        hits = inventory.counts_for(item.names, uses)
        since = added(item.kind, item.ref)
        found.append(Row(item.name, item.kind, item.tokens, sum(uses[h] for h in hits),
                         max((last[h] for h in hits), default=""), since is not None and since > young,
                         inventory.short(item.project), item.ref))
    return sorted(found, key=lambda r: (r.uses > 0, r.new, -(r.tokens or 0), r.name))


def line(row):
    tokens = "?" if row.tokens is None else row.tokens
    last = row.last or ("new" if row.new else "-")
    kind = f"{row.kind} {row.project}".strip()
    return f"{row.name:<30.30} {kind:<36.36} {tokens:>6} {row.uses:>5}  {last}"


def unused(found):
    return [r for r in found if not r.uses and not r.new]


def summary(found, days):
    new = sum(1 for r in found if not r.uses and r.new)
    young = ""
    if new:
        items, verb = ("items", "are") if new > 1 else ("item", "is")
        young = f"; {new} new {items} (added in the last {NEW_DAYS} days) {verb} not counted"
    idle = unused(found)
    local = Counter()  # project: tokens of its unused items
    for r in idle:
        if r.project and r.tokens:
            local[r.project] += r.tokens
    more = "".join(f", plus {n} in each {project} session" for project, n in local.most_common())
    return (f"{len(idle)} of {len(found)} unused in the last {days} days{young}. Removing the unused "
            f"would save about {sum(r.tokens or 0 for r in idle if not r.project)} tokens per session{more} "
            "(? is not measured; /context shows it).")


def table(found, days):
    head = f"{'#':>3}  {'name':<30} {'kind':<36} {'tokens':>6} {'uses':>5}  last used"
    how = {}  # where it goes: [what to add or run there]
    for r in unused(found):
        where, what = (part.format(**r._asdict()) for part in OFF[r.kind])
        how.setdefault(where, []).append(what)
    lines = [head] + [f"{i:>3}  {line(r)}" for i, r in enumerate(found, 1)] + ["", summary(found, days)]
    if how:
        lines += ["", "To turn the unused ones off:"]
        lines += [f"  {where}: {', '.join(whats)}" for where, whats in how.items()] + [HARNESS]
    return "\n".join(lines)
