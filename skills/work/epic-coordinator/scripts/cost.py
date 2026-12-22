#!/usr/bin/env python3
"""The Claude Code usage of one epic so far, next to its estimate, from the session records on this computer. It
runs no model, so it costs no tokens. The prices come from the worklog skill (ledger.py, models.json): they are
estimates at API list prices.

Usage: cost.py <epic> [--json | --db]
  --db  print the document for the epic page: write it with db_write to usage/current

A reply counts for the epic when one of these is true:
  - coordinator: the prompt that started it is the /epic-coordinator <epic> command, or the cron prompt
    that starts with "Run python3 .../check.py <epic>"
  - work: its git branch carries a ticket key of the epic, its session loaded the <epic> skill, or epic.json
    lists its session in extra_sessions
The script gives no cost for each task: one session often works on several repos and tasks.
"""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

WORKLOG = Path.home() / ".claude" / "skills" / "worklog"
sys.path.insert(0, str(WORKLOG))
from ledger import PROJECTS, SYNTHETIC, active_minutes, price, records  # noqa: E402


def prompt_text(d):
    """The text of a prompt the user (or a cron job) sent, else None: tool results and injected text are not."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
        return None
    content = (d.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list) and not any(b.get("type") == "tool_result" for b in content):
        return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
    return None


def loads_skill(d, epic):
    content = (d.get("message") or {}).get("content")
    if d.get("type") == "assistant" and isinstance(content, list):
        return any(b.get("type") == "tool_use" and b.get("name") == "Skill"
                   and (b.get("input") or {}).get("skill") == epic for b in content)
    text = prompt_text(d) or ""
    return f"<command-name>/{epic}</command-name>" in text


def main(argv):
    epic = argv[0] if argv and not argv[0].startswith("-") else sys.exit(__doc__)
    cfg = json.loads((Path(os.environ.get("EPICS_DIR", Path.home() / "dev" / "docs" / "epics")) / epic / "epic.json").read_text())
    keys = [k.upper() for k in cfg["tickets"]]
    since = datetime.fromisoformat(cfg["since"]).timestamp()
    extra = set(cfg.get("extra_sessions", []))

    cost, stamps, sessions = defaultdict(float), defaultdict(list), defaultdict(set)
    for path in PROJECTS.glob("*/*.jsonl"):
        if path.stat().st_mtime < since:
            continue
        lines = list(records(path))
        whole = path.stem in extra or any(loads_skill(d, epic) for d in lines)
        coordinating, seen = False, set()
        for d in lines:
            text = prompt_text(d)
            if text is not None:
                start = text.lstrip()
                coordinating = epic in text and (start.startswith("Run python3") and "check.py" in start[:120]
                                                 or "<command-name>/epic-coordinator</command-name>" in text)
            msg = d.get("message") or {}
            if d.get("type") != "assistant" or not msg.get("usage") or msg.get("model") == SYNTHETIC:
                continue
            if msg.get("id") in seen:
                continue
            seen.add(msg.get("id"))
            if coordinating:
                part = "coordinator"
            elif whole or any(k in (d.get("gitBranch") or "").upper() for k in keys):
                part = "work"
            else:
                continue
            cost[part] += price({**msg["usage"], "model": msg.get("model")})
            if d.get("timestamp"):
                stamps[part].append(d["timestamp"])
            sessions[part].add(path.stem)

    def row(part):
        return {"cost": round(cost.get(part, 0), 2), "sessions": len(sessions.get(part, ())),
                "minutes": round(active_minutes(stamps.get(part, [])))}

    work, coord = row("work"), row("coordinator")
    total = round(work["cost"] + coord["cost"], 2)
    est = cfg.get("estimate")
    updated = datetime.now().strftime("%d %b %H:%M")

    if "--db" in argv:
        print(json.dumps({"total": total, "coordinator": coord["cost"], "estimate": est, "updated": updated}))
        return
    if "--json" in argv:
        print(json.dumps({"epic": epic, "total": total, "estimate": est, "work": work, "coordinator": coord,
                          "updated": updated}))
        return
    print(f"{'Part':<14} {'Cost':>9} {'Sessions':>9} {'Active':>9}")
    for name, r in (("Work", work), ("Coordinator", coord)):
        print(f"{name:<14} {'$%.2f' % r['cost']:>9} {r['sessions']:>9} {r['minutes']:>7} m")
    print(f"{'Epic total':<14} {'$%.2f' % total:>9}" + (f"   estimate ${est[0]}-{est[1]}" if est else ""))
    print("Estimates at API list prices.")


if __name__ == "__main__":
    main(sys.argv[1:])
