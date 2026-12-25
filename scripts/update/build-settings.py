#!/usr/bin/env python3
"""Put the settings of one repo into ~/.claude/settings.json, and leave every other entry there alone.

    build-settings.py SETTINGS TARGET STATE [PROFILE]

Objects merge key by key, lists gain the repo's items, and any other value is replaced. STATE keeps a
copy of what the last run installed, so an entry that has left SETTINGS since is taken out of TARGET. PROFILE is a settings file for one kind of machine, put on top of
SETTINGS first; the two then count as one.

When something else changed one of the repo's own entries in TARGET (/config, a hand edit), the script
names it and stops, so the change can be moved into the repo instead of being overwritten. Set
HARNESS_FORCE=1 to overwrite it anyway; the old file is backed up first.

The keys in SESSION are the exception: /model and /effort write them during normal use, so a change to
them does not stop the script, and the repo's values come back.

Exit codes: 0 written or already current, 3 stopped at a change.
"""

import json
import os
import shutil
import sys
import time

SESSION = ("model", "effortLevel", "modelSettings")


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def install(live, last, new):
    """live with new put in, and with what only last had taken out."""
    if isinstance(new, dict):
        live, last = (v if isinstance(v, dict) else {} for v in (live, last))
        out = dict(live)
        for key in last.keys() & live.keys() - new.keys():
            out[key] = remove(live[key], last[key])
            if out[key] in (None, {}, []):
                del out[key]
        for key, value in new.items():
            out[key] = install(live.get(key), last.get(key), value)
        return out
    if isinstance(new, list):
        live, last = (v if isinstance(v, list) else [] for v in (live, last))
        return new + [item for item in live if item not in new and item not in last]
    return new


def remove(live, last):
    """What is left of live without last: a value that was changed since stays."""
    if isinstance(last, (dict, list)) and isinstance(live, type(last)):
        return install(live, last, type(last)())
    return None if live == last else live


def changes(live, last, new, path=""):
    """The repo's entries that something else changed or took out of live, one line each."""
    if isinstance(new, dict) and isinstance(live, dict):
        yield from key_changes(live, last if isinstance(last, dict) else {}, new, path)
    elif isinstance(new, list) and isinstance(live, list):
        for item in last if isinstance(last, list) else []:
            if item in new and item not in live:
                yield f"{path}: gone, repo has {json.dumps(item)}"
    elif live not in (last, new):
        yield f"{path}: live {json.dumps(live)}, repo {json.dumps(new)}"


def key_changes(live, last, new, path):
    """changes() for each key of an object."""
    for key, value in new.items():
        name = f"{path}.{key}" if path else key
        if name in SESSION:
            continue
        if key in live:
            yield from changes(live[key], last.get(key), value, name)
        elif key in last:
            yield f"{name}: gone, repo has {json.dumps(value)}"


def main():
    if len(sys.argv) not in (4, 5):
        sys.exit("usage: build-settings.py SETTINGS TARGET STATE [PROFILE] (after an update of this script: run update.sh again)")
    source, target, state = sys.argv[1:4]
    new, live, last = load(source), load(target), load(state)
    if len(sys.argv) == 5:
        new = install(new, {}, load(sys.argv[4]))

    found = list(changes(live, last, new)) if live else []
    if found and os.environ.get("HARNESS_FORCE") != "1":
        print(f"warn: these settings of {source} were changed in {target}. Not overwriting them:", file=sys.stderr)
        print("\n".join("  " + line for line in found), file=sys.stderr)
        print("Move the change into the repo, or re-run with HARNESS_FORCE=1.", file=sys.stderr)
        return 3
    if found:
        backup = f"{target}.harness-backup-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(target, backup)
        print(f"backed up the old settings.json to {backup}")

    wanted = install(live, last, new)
    if wanted == live:
        print("settings.json is current")
    else:
        write(target, wanted)
        print("wrote settings.json")
    write(state, new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
