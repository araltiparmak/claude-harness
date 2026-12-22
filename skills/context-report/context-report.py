#!/usr/bin/env python3
"""What loads into every Claude Code session, what each item adds in tokens, and how often you used it. A report
only: it changes no file.

  context-report.py [DAYS]   every skill, plugin and MCP server, unused ones first and the most expensive first,
                             from the transcripts of the last DAYS days (default 90)

Tokens and kinds come from inventory.py of the worklog skill, which sits next to this skill's folder (in the repo
and in ~/.claude/skills alike); worklog's Misc box reads it too. An item added in the
last NEW_DAYS days is marked new: too young to judge, so it does not count as unused. Under the table, a line per
kind says where an item of that kind is removed.
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "worklog"))
# worklog's inventory.py: the skills, plugins and MCP servers that load into a session, and their tokens
import inventory  # noqa: E402
from inventory import HOME, PLUGINS, PROJECTS, SKILLS, load  # noqa: E402

MINE = HERE.parent.parent  # the repo that holds this skill
PRIVATE = Path(os.environ.get("PRIVATE_DIR", HOME / "dev" / "private-skills")).expanduser().resolve()
ROOTS = ((MINE, "own"), (PRIVATE, "private"))
NEW_DAYS = 14

COMMAND = re.compile(r"<command-name>/([\w:.-]+)</command-name>")
HINT = re.compile(r'"Skill"|"Agent"|"Task"|mcp__|<command-name>')  # lines worth parsing

# Where an item of each kind is removed, in your user settings unless it says otherwise. A kind with a project or
# path after it uses the key before that.
SKILL_OFF = '"<name>": "off" under skillOverrides (Claude Code only; the skill itself stays)'
PLUGIN_PROJECT, MCP_LOCAL = "plugin, project", "mcp, local"  # kinds that carry a project path after them
REMOVE = {
    "own": SKILL_OFF, "private": SKILL_OFF, "external": SKILL_OFF, "local": SKILL_OFF, "account": SKILL_OFF,
    "plugin": '"<plugin id>": false under enabledPlugins',
    "plugin, account": '"<name>@synced": false under enabledPlugins',
    PLUGIN_PROJECT: "claude plugin disable <plugin id> --scope project, run in that project",
    "mcp, user": "claude mcp remove <name> -s user",
    MCP_LOCAL: "claude mcp remove <name> -s local, run in that project",
    "mcp, claude.ai": '{"serverName": "<name>"} under deniedMcpServers (Claude Code only), or /mcp per project',
    "mcp, other": "it comes from a plugin or a built-in mod: disable that in /plugin, or /mcp per project",
}
HARNESS = "With claude-harness, put settings in claude/settings.json and run scripts/update/update.sh."


class Row(NamedTuple):
    """One line of the report."""
    name: str
    kind: str
    tokens: Optional[int]  # what it adds to every session; None when not measured
    uses: int
    last: str  # the last day it was used; "" for none
    new: bool  # added in the last NEW_DAYS days


def usage(days):
    """(uses, last day) per name, from the transcripts of the last days: skills by Skill call or slash command,
    agents by subagent type, MCP servers by their tools. A plugin's items count under plugin:item."""
    uses, last = Counter(), {}
    for entry in entries(time.time() - days * 86400):
        day = entry.get("timestamp", "")[:10]
        for name in names_in(entry):
            uses[name] += 1
            last[name] = max(last.get(name, ""), day)
    return uses, last


def entries(since):
    """The transcript entries, from files changed since that time, that may name a skill, agent or MCP tool."""
    for file in PROJECTS.rglob("*.jsonl") if PROJECTS.is_dir() else []:
        if file.stat().st_mtime < since:
            continue
        for line in file.read_text(errors="replace").splitlines():
            if HINT.search(line):
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def names_in(entry):
    """The names one entry uses: Skill calls, subagents, MCP servers (mcp:<server>) and slash commands."""
    content = (entry.get("message") or {}).get("content")
    blocks = content if isinstance(content, list) else [{"type": "text", "text": content or ""}]
    names = []
    for block in (b for b in blocks if isinstance(b, dict)):
        if block.get("type") == "tool_use":
            names.append(tool_name(block.get("name", ""), block.get("input") or {}))
        elif block.get("type") == "text":
            names += COMMAND.findall(block.get("text", ""))
    return [n for n in names if n]


def tool_name(tool, args):
    """The name a tool call uses, or "" for a tool that names none."""
    if tool == "Skill":
        return args.get("skill", "")
    if tool in ("Agent", "Task"):
        return args.get("subagent_type", "")
    return "mcp:" + tool.split("__")[1] if tool.startswith("mcp__") else ""


def added(kind, ref):
    """When an item was added (seconds since the epoch), or None when unknown: a skill by the commit that first
    added its SKILL.md (renames followed), else by the file's creation time; a plugin by its install time. claude.ai
    rewrites synced skills and plugins on every sync, and MCP servers record no date, so those have none."""
    if kind in ("own", "private", "external", "local"):
        return created(SKILLS / ref / "SKILL.md")
    if kind == "plugin" or kind.startswith(PLUGIN_PROJECT):
        installs = load(PLUGINS / "installed_plugins.json").get("plugins", {}).get(ref, [])
        stamps = [datetime.fromisoformat(i["installedAt"].replace("Z", "+00:00")).timestamp()
                  for i in installs if i.get("installedAt")]
        return min(stamps, default=None)
    return None


def created(file):
    """When git first recorded a file, or when the file was made: an untracked file, or one outside git."""
    try:
        file = file.resolve(strict=True)
    except OSError:
        return None
    log = subprocess.run(["git", "log", "--follow", "--diff-filter=A", "--format=%at", "--", file.name],
                         cwd=file.parent, capture_output=True, text=True)
    if log.returncode == 0 and log.stdout.split():
        return int(log.stdout.split()[-1])
    info = file.stat()
    return getattr(info, "st_birthtime", info.st_mtime)


def shown_kind(kind, project):
    """The kind as the report shows it: a project plugin and a local server also name their folder, as
    "plugin, project ~/dev/site" and "mcp, local, ~/dev/site"."""
    if project and kind == PLUGIN_PROJECT:
        return f"{kind} {inventory.short(project)}"
    if project and kind == MCP_LOCAL:
        return f"{kind}, {inventory.short(project)}"
    return kind


def rows(days):
    """A Row per item: unused first, then new, then used; the most expensive first within each."""
    uses, last = usage(days)
    young = time.time() - NEW_DAYS * 86400
    found = []
    for name, kind, cost, ref, project, names in inventory.items(ROOTS):
        hits = inventory.counts_for(names, uses)
        since = added(kind, ref)
        found.append(Row(name, shown_kind(kind, project), cost, sum(uses[h] for h in hits), max((last[h] for h in hits), default=""),
                         since is not None and since > young))
    return sorted(found, key=lambda r: (r.uses > 0, r.new, -(r.tokens or 0), r.name))


def line(row):
    tokens = "?" if row.tokens is None else row.tokens
    last = row.last or ("new" if row.new else "-")
    return f"{row.name:<30.30} {row.kind:<36.36} {tokens:>6} {row.uses:>5}  {last}"


def unused(found):
    return [r for r in found if not r.uses and not r.new]


def summary(found, days):
    new = sum(1 for r in found if not r.uses and r.new)
    young = ""
    if new:
        items, verb = ("items", "are") if new > 1 else ("item", "is")
        young = f"; {new} new {items} (added in the last {NEW_DAYS} days) {verb} not counted"
    idle = unused(found)
    return (f"{len(idle)} of {len(found)} unused in the last {days} days{young}. Removing the unused "
            f"would save about {sum(r.tokens or 0 for r in idle)} tokens per session "
            "(? is not measured; /context shows it).")


def remove_key(kind):
    """The REMOVE key of a kind: "plugin, project ~/dev/site" and "mcp, local, ~/dev/site" lose their path."""
    for key in (PLUGIN_PROJECT, MCP_LOCAL):
        if kind.startswith(key):
            return key
    return kind


def table(found, days):
    head = f"{'#':>3}  {'name':<30} {'kind':<36} {'tokens':>6} {'uses':>5}  last used"
    kinds = {}  # hint: [kinds], so kinds with the same hint share a line
    for kind in sorted({remove_key(r.kind) for r in unused(found)} & REMOVE.keys()):
        kinds.setdefault(REMOVE[kind], []).append(kind)
    how = [f"  {', '.join(names)}: {hint}" for hint, names in kinds.items()]
    return "\n".join([head] + [f"{i:>3}  {line(r)}" for i, r in enumerate(found, 1)] + ["", summary(found, days)]
                     + (["", "Where to remove an unused item, by kind:"] + how + [HARNESS] if how else []))


def main(args):
    if len(args) > 1 or (args and not args[0].isdigit()):
        sys.exit(__doc__)
    days = int(args[0]) if args else 90
    print(table(rows(days), days))


if __name__ == "__main__":
    main(sys.argv[1:])
