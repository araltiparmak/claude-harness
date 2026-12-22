"""How the sessions used Claude, from the ledger alone: measures gives the figures, and tips gives what to try
when a figure crosses its line in TIPS."""
from operator import ge, gt, lt

from ledger import BIG_CONTEXT, SENT, add_tokens, cost

TOP = 10  # the most expensive sessions listed
MIN_SESSIONS = 5  # fewer sessions than this give no tips


def over(part, whole):
    """part / whole, None when there is nothing to divide by."""
    return part / whole if whole else None


def share(rows, field, part):
    """The part of the cost, over the rows that recorded the field."""
    known = [r for r in rows if field in r]
    return over(sum(part(r) for r in known), sum(cost(r) for r in known))


def token_totals(rows):
    """{model: {in, out, read, write}} over the rows."""
    totals = {}
    for r in rows:
        for model, tokens in r.get("tokens_by_model", {}).items():
            add_tokens(totals, model, tokens)
    return {m: t for m, t in totals.items() if any(t.values())}


def context_stats(contexts):
    """The sizes of the contexts the sessions recorded."""
    peaks, n = [c["peak"] for c in contexts], max(len(contexts), 1)
    return {"sessions": len(contexts), "avg": sum(c["avg"] for c in contexts) // n, "peak_avg": sum(peaks) // n,
            "peak": max(peaks, default=0), "big": sum(p > BIG_CONTEXT for p in peaks)}


def measures(rows):
    """How the sessions used tokens and how smoothly they went. A share is of cost over the sessions that
    recorded the field, and an average is over the rated sessions; None when none did."""
    tokens = token_totals(rows)
    contexts = [r["context"] for r in rows if "context" in r]
    counted = [c for c in contexts if "replies" in c]
    rated = [r for r in rows if "prompts" in r]  # rows recorded before these were kept have none
    prompts = sum(r["prompts"] for r in rated)
    return {
        "cost": sum(cost(r) for r in rows), "sessions": len(rows), "tokens": tokens,
        "cache_hit": over(sum(t["read"] for t in tokens.values()), sum(t[k] for t in tokens.values() for k in SENT)),
        "big": share(rows, "context", lambda r: cost(r) if r["context"]["peak"] > BIG_CONTEXT else 0),
        "subagents": share(rows, "subagent_cost", lambda r: r["subagent_cost"]),
        "idle": share(rows, "edits", lambda r: 0 if r["edits"] or r["review"] else cost(r)),
        "rated": len(rated),
        "prompts": over(prompts, len(rated)),
        "interrupted": over(sum(r["interrupts"] > 0 for r in rated), len(rated)),
        "context": context_stats(contexts),
        "compacted": sum(c["compactions"] > 0 for c in contexts),
        "late": over(sum(c["over200"] for c in counted), sum(c["replies"] for c in counted)),
        "switched": sum(r.get("switches", 0) > 0 for r in rows),
        "paused": sum(r.get("pauses", 0) > 0 for r in rows),
        "lines": [sum(r["lines"][i] for r in rows if "lines" in r) for i in (0, 1)],
        "out_per_prompt": over(sum(t["out"] for t in token_totals(rated).values()), prompts),
        "top": sorted(rows, key=lambda r: -cost(r))[:TOP]}


# A tip shows when its measure crosses its line: (measure, test, line, what was found, what to try), the costliest
# habit first. The lines are rules of thumb, not targets.
TIPS = [
    ("big", gt, 0.5, f"{{:.0%}} of the cost came from sessions whose context grew past {BIG_CONTEXT // 1000}k tokens.",
     "Every reply re-reads the whole context, so a long session gets dearer with each turn. Start a fresh session "
     "for each task (/clear), and point Claude at files and line ranges instead of whole folders."),
    ("late", gt, 0.1, "{:.0%} of the replies went out with more than 200k tokens of context.",
     "Every reply re-reads all of it, and a very full context gives worse answers. Compact or hand over at about "
     "150k, and do not carry a big session into a new task."),
    ("cache_hit", lt, 0.85, "Only {:.0%} of the input came from the prompt cache.",
     "The cache expires after a pause (an hour on a Claude plan, 5 minutes with an API key), and the next reply "
     "pays full price for the whole context. Finish a task in one sitting, or start fresh after a long break "
     "instead of resuming."),
    ("idle", gt, 0.25, "{:.0%} of the cost went to sessions that changed no files and reviewed nothing.",
     "Questions are fine. For exploration, a narrower first prompt (the file, the symptom, what you expect) usually "
     "gets there in fewer turns."),
    ("subagents", gt, 0.3, "Subagents used {:.0%} of the cost.",
     "Each one starts with an empty context and reads everything again; keep them for wide searches and independent "
     "work, not small steps."),
    ("interrupted", gt, 0.2, "You stopped Claude in {:.0%} of sessions.",
     "That often means it set off in the wrong direction. Plan mode (shift+tab) or a first prompt that states the "
     "goal and the limits helps it start right."),
    ("paused", ge, 3, "{} sessions had a break of more than an hour.",
     "The cache expires after a pause, so the next reply re-writes the whole context. After a long break, start "
     "a new session from a short hand-over note."),
    ("switched", ge, 3, "{} sessions changed model in the middle.",
     "Every change re-writes the cache. Choose the model at the start, and open a new session for another model."),
    ("compacted", ge, 3, "{} sessions ran out of context and were compacted.",
     "Compaction loses detail. Split long tasks into sessions, with a short hand-over note."),
]
PER_SESSION = ("interrupted",)  # averages over the sessions that recorded prompts (rated)


def tips(m):
    """What to try: (what was found, what to try) for each measure in TIPS past its line. None with fewer than
    MIN_SESSIONS sessions; a PER_SESSION measure also needs MIN_SESSIONS rated sessions."""
    if m["sessions"] < MIN_SESSIONS:
        return []
    found = []
    for name, crossed, line, finding, advice in TIPS:
        value = None if name in PER_SESSION and m["rated"] < MIN_SESSIONS else m[name]
        if value is not None and crossed(value, line):
            found.append((finding.format(value), advice))
    return found
