"""The data files in <DEV_DIR>/worklog-data that the commands save and read, other than the ledger (ledger.py) and
commits.json (github.py). Other modules use them as store.NAME, so a test can move them all with one patch."""
import json

from settings import DATA

MAPPED = DATA / "mapped.json"  # {session: key, or SKIP}: the tickets chosen with map
NOTES = DATA / "notes.json"  # {key: one-line outcome}: saved with note
PARENTS = DATA / "parents.json"  # {child: parent}: saved with parent
JIRA_CACHE = DATA / "jira.json"  # {key: issue, or {unknown: day} or {refused: day}}
NOTED = DATA / "noted.json"  # {key: hash of its titles when prepare last offered them}
BUSY = DATA / "in_progress.json"  # {past day: {key: summary}}; a past day does not change
PULLS = DATA / "pulls.json"  # {since, until, at, prs}: what prepare fetched, for report to reuse
SKIP = "-"  # map SESSION -: seen, no ticket


def saved(file):
    """The JSON in a data file, {} when there is none."""
    return json.loads(file.read_text()) if file.exists() else {}


def write(file, found):
    """Writes found to a data file, and makes its folder when it is missing."""
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, indent=1, ensure_ascii=False))


def save(file, found, say=True):
    """Merges {name: value} into a data file and, with say, says how many it holds."""
    merged = {**saved(file), **found}
    write(file, merged)
    if say:
        print(f"{len(found)} saved; {len(merged)} in {file}")
