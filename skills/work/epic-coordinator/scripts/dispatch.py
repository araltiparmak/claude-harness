#!/usr/bin/env python3
"""Starts one background Claude session for each repo of the given tasks of an epic. Starting them costs no model
call; each session then works, and uses tokens, on its own. `claude agents` shows them all.

Usage: dispatch.py <epic>                 list the tasks and their sessions, start nothing
       dispatch.py <epic> <task>... [--dry-run]
  --dry-run  print what would start, start nothing

A session starts in ~/dev/<repo>, takes the model and the permission mode of a new session there, and is named
<epic>-task-<N>-<repo>. No session starts for a name that is already open, or above the limit: "parallel" in
epic.json, default 3, counts the open sessions of the epic. A session is open until it is done, failed or stopped.

Exit codes: 0 all started or already open, 1 at least one did not start.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from epic import EPICS, config

DEV = Path.home() / "dev"
PARALLEL = 3
EPIC = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")  # kebab case: never an option of claude or a path
PROMPT = """Do task {task} ({title}) of the epic {epic}, only its part in this repo.

1. Read {notes} first, above all its section "Before you code a task", and task {task} on the epic page it names.
2. If an open question blocks the task, or its acceptance criteria are unclear, stop and ask me. Do not guess.
3. Work on a new branch whose name contains the ticket key of this task. The keys of the epic: {tickets}.
4. Run the checks of this repo and read their output. Then open a pull request, with the ticket key in its title and
   the acceptance criteria in its description. Do not merge it.
5. End with the link of the pull request and what I have to decide."""


def sessions(epic):
    """{name: state} of the background sessions of the epic; an open one wins over an old one with the same name."""
    out = subprocess.run(["claude", "agents", "--json", "--all"], capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"claude agents failed: {(out.stderr or out.stdout).strip()}")
    found = {}
    for row in json.loads(out.stdout):
        name = row.get("name") or ""
        if row.get("kind") == "background" and re.match(re.escape(epic) + r"-task-", name):
            if not is_open(found.get(name)):
                found[name] = row.get("state")
    return found


def is_open(state):
    return state in ("working", "blocked")


def session_name(epic, task, repo):
    return f"{epic}-task-{task}-{repo}"


def prompt(cfg, epic, task):
    return PROMPT.format(task=task, title=cfg["tasks"][task]["name"], epic=epic, notes=EPICS / epic / "epic.md",
                         tickets=", ".join(cfg["tickets"]))


def start(name, folder, text):
    """None when the session started, else why not."""
    if not folder.is_dir():
        return f"no folder {folder}"
    out = subprocess.run(["claude", "--bg", "--name", name, text], cwd=folder, capture_output=True, text=True)
    return None if out.returncode == 0 else (out.stderr or out.stdout).strip()


def listing(cfg, epic, running):
    for task, entry in cfg["tasks"].items():
        print(f"Task {task} {entry['name']}")
        for repo in entry["repos"]:
            print(f"  {repo}: {running.get(session_name(epic, task, repo)) or 'no session'}")


def why_not(cfg, epic, task, repo, count, dry):
    """Starts the session of one repo. None when it started, or would in a dry run, else why not."""
    limit = cfg.get("parallel", PARALLEL)
    if count >= limit:
        return f"{count} sessions are open, and the limit is {limit}"
    return None if dry else start(session_name(epic, task, repo), DEV / repo, prompt(cfg, epic, task))


def dispatch(cfg, epic, tasks, running, dry):
    """Starts the sessions, one line each. True when none failed or was held back."""
    count, fine = sum(map(is_open, running.values())), True
    for task, repo in [(task, repo) for task in tasks for repo in cfg["tasks"][task]["repos"]]:
        name = session_name(epic, task, repo)
        if is_open(running.get(name)):
            print(f"OPEN {name} ({running[name]})")
            continue
        problem = why_not(cfg, epic, task, repo, count, dry)
        if problem:
            print(f"NOT STARTED {name}: {problem}")
            fine = False
        else:
            count += 1
            print(f"{'WOULD START' if dry else 'STARTED'} {name}")
    return fine


def main(argv):
    names = [arg for arg in argv if not arg.startswith("-")]
    if not names or set(argv) - set(names) - {"--dry-run"}:
        sys.exit(__doc__)
    match = EPIC.fullmatch(names[0])
    if not match:
        sys.exit(f"Not an epic name in kebab case: {names[0]}")
    epic, tasks = match.group(), list(dict.fromkeys(names[1:]))
    cfg = config(epic)
    unknown = [task for task in tasks if task not in cfg["tasks"]]
    if unknown:
        sys.exit(f"No task {', '.join(unknown)} in epic.json. Its tasks: {', '.join(cfg['tasks'])}")
    running = sessions(epic)
    if not tasks:
        listing(cfg, epic, running)
        return 0
    return 0 if dispatch(cfg, epic, tasks, running, "--dry-run" in argv) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
