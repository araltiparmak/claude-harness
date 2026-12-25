#!/usr/bin/env python3
"""The Claude Code usage of one epic so far, next to its estimate, from the session records on this computer. It
runs no model, so it costs no tokens. The prices come from the worklog skill (ledger.py, models.json): they are
estimates at API list prices.

Usage: cost.py <epic> [--db]
  --db  print the document for the epic page: write it with db_write to usage/current

A reply counts for the epic when one of these is true:
  - coordinator: the prompt that started it ran the epic's coordinator, by hand, in a session job or on a tick
  - work: its git branch names a ticket of the epic, its session loaded the <epic> skill, or epic.json lists its
    session in extra_sessions
The script gives no cost for each task: one session often works on several repos and tasks.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from epic import config, names_ticket

sys.path.append(str(Path.home() / ".claude" / "skills" / "worklog"))  # update.sh links it there
from ledger import PROJECTS, SYNTHETIC, active_minutes, price, records  # noqa: E402


def prompt_text(d):
    """The text of a prompt, else None: a tool result, injected text and a subagent's task are not prompts."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
        return None
    content = (d.get("message") or {}).get("content") or ""
    if isinstance(content, str):
        return content
    if any(block.get("type") == "tool_result" for block in content):
        return None
    return "\n".join(block.get("text", "") for block in content if block.get("type") == "text")


def coordinates(prompt, epic):
    """Whether a prompt runs the coordinator of this epic: the command, the prompt of a session job, or the one that
    tick.sh sent before it used the command. Sessions from when the skill was called epic-coordinator
    count too."""
    names_epic = re.search(rf"(<command-args>|check\.py |/epic(?:-coordinator)? ){re.escape(epic)}(?![\w-])", prompt)
    return bool(names_epic) and (re.search(r"<command-name>/epic(-coordinator)?</command-name>", prompt) is not None
                                 or prompt.startswith(("Run python3 ", "check.py already ran for this tick.")))


def loads_skill(d, epic):
    """Whether a line loads the skill named after the epic, as a command or through the Skill tool."""
    if d.get("type") == "assistant":
        return any(block.get("name") == "Skill" and (block.get("input") or {}).get("skill") == epic
                   for block in d["message"]["content"])
    return f"<command-name>/{epic}</command-name>" in (prompt_text(d) or "")


def replies(path, cfg, epic):
    """(part, line) of each reply in a session that counts for the epic, where part is work or coordinator."""
    lines = sorted(records(path), key=lambda d: d.get("timestamp") or "")  # puts a subagent after its prompt
    whole = path.stem in cfg.get("extra_sessions", []) or any(loads_skill(d, epic) for d in lines)
    coordinating, seen = False, set()
    for d in lines:
        prompt = prompt_text(d)
        if prompt is not None:
            coordinating = coordinates(prompt.lstrip(), epic)
        reply = d["message"] if d.get("type") == "assistant" else {}
        if not reply.get("usage") or reply.get("model") == SYNTHETIC or reply.get("id") in seen:
            continue
        seen.add(reply.get("id"))  # a reply is written once per content block
        if coordinating:
            yield "coordinator", d
        elif whole or names_ticket(cfg, d.get("gitBranch") or ""):
            yield "work", d


def usage(cfg, epic):
    """{part: {cost, sessions, minutes}} since the epic began."""
    since = datetime.fromisoformat(cfg["since"]).timestamp()
    found = {"work": [], "coordinator": []}
    for path in PROJECTS.glob("*/*.jsonl"):
        if path.stat().st_mtime >= since:
            for part, d in replies(path, cfg, epic):
                reply = d["message"]
                cost = price({**reply["usage"], "model": reply.get("model")})
                found[part].append((path.stem, d.get("timestamp"), cost))
    return {part: {"cost": round(sum(cost for _, _, cost in rows), 2), "sessions": len({s for s, _, _ in rows}),
                   "minutes": round(active_minutes([at for _, at, _ in rows if at]))} for part, rows in found.items()}


def main(argv):
    epic = argv[0] if argv and not argv[0].startswith("-") else sys.exit(__doc__)
    cfg = config(epic)
    parts, estimate = usage(cfg, epic), cfg.get("estimate")
    total = round(parts["work"]["cost"] + parts["coordinator"]["cost"], 2)
    if "--db" in argv:
        print(json.dumps({"total": total, "coordinator": parts["coordinator"]["cost"], "estimate": estimate,
                          "updated": datetime.now().strftime("%d %b %H:%M")}))
        return
    print(f"{'Part':<14} {'Cost':>9} {'Sessions':>9} {'Active':>9}")
    for part, row in parts.items():
        print(f"{part.capitalize():<14} {'$%.2f' % row['cost']:>9} {row['sessions']:>9} {row['minutes']:>7} m")
    window = f"   estimate ${estimate[0]}-{estimate[1]}" if estimate else ""
    print(f"{'Epic total':<14} {'$%.2f' % total:>9}{window}")
    print("Estimates at API list prices.")


if __name__ == "__main__":
    main(sys.argv[1:])
