"""What the scripts here share: the epic's folder and config, its ticket keys, and GitHub through the gh CLI."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

EPICS = Path(os.environ.get("EPICS_DIR") or Path.home() / "dev" / "docs" / "epics")


def config(epic):
    """epic.json, the config that people edit."""
    return json.loads((EPICS / epic / "epic.json").read_text())


def names_ticket(cfg, text):
    """Whether a title or a branch names a ticket of the epic. The key's number has to end there: ABC-1 is not in
    ABC-12. A key without a number, such as ABC-, stands for the whole project."""
    return any(re.search(re.escape(key) + r"(?!(?<=\d)\d)", text, re.I) for key in cfg["tickets"])


def brief(text, limit):
    """The text on one line, cut off at the limit."""
    return " ".join(text.split())[:limit]


class GhFailed(Exception):
    """gh gave no answer; the message says why."""


def try_gh(*args):
    """What gh prints, for a caller that can go on without it."""
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode:
        raise GhFailed(f"gh {' '.join(args[:2])} failed: {out.stderr.strip()}")
    return out.stdout


def gh(*args):
    """What gh prints. When gh fails the script stops, so a failed call never looks like an empty answer."""
    try:
        return try_gh(*args)
    except GhFailed as problem:
        sys.exit(str(problem))


def pull_request(owner, repo, number, fields):
    """The given GraphQL fields of one pull request."""
    query = "query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){%s}}}" % fields
    answer = gh("api", "graphql", "-f", f"query={query}", "-f", f"o={owner}", "-f", f"r={repo}", "-F", f"n={number}")
    return json.loads(answer)["data"]["repository"]["pullRequest"]
