"""The ledger: one row per Claude Code session, read from its transcript and its subagents' transcripts, kept in
<DEV_DIR>/worklog-data/sessions.jsonl so a session still counts after Claude Code deletes its transcript.

A row: id, title, first prompt, cwd, branches, start and end, the ticket-shaped keys it names, whether it edited
files or reviewed a pull request, cost and tokens per model, the share of the cost per repo, subagent cost, context
sizes, active minutes, the prompts, interrupts and failed tool calls, and what it used (skills, slash commands, MCP
servers, hooks, subagents).

A session's cost and tokens are Claude Code's own figures when ~/.claude.json still holds them, since they count
API calls the transcript leaves out; otherwise its replies priced at the list prices in models.json. What a model
missing there cost is a guess, and the row keeps it by model id (guessed).
"""
import json
import os
import re
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from settings import DATA, DEV

PRICING = json.loads((Path(__file__).resolve().parent / "models.json").read_text())
MODELS = PRICING["models"]
CLAUDE_STATE = Path.home() / ".claude.json"  # Claude Code's figures for the last session in each folder
STATE_TOKENS = {"in": "inputTokens", "out": "outputTokens", "write": "cacheCreationInputTokens",
                "read": "cacheReadInputTokens"}
WAIT = 30  # seconds; Claude Code writes ~/.claude.json about a second after the SessionEnd hook starts
BACKGROUND = "Background"  # Claude Code's own calls, on a model none of the session's replies used
LEDGER = DATA / "sessions.jsonl"
PROJECTS = Path.home() / ".claude" / "projects"
KEY_SHAPE = re.compile(r"\b[A-Za-z][A-Za-z0-9]{1,9}-\d+\b")  # the ledger keeps these; the report filters them
REVIEW_SKILLS = ("code-review", "pr-review")  # a skill or slash command of these names reviews a pull request
REVIEW = re.compile(r"gh pr (diff|review|checkout)|<command-name>/(?:[\w.-]+:)?(?:%s)</command-name>"
                    % "|".join(REVIEW_SKILLS))
COMMAND = re.compile(r"<command-name>/([\w:.-]+)</command-name>")
# Shell commands that write a file: Claude edits through Bash too.
WRITES = re.compile(r"\b(sed|perl) -\w*i|\btee\b|\bcat\s*>(?!&)|write_text\(|open\([^)\n]*['\"][wa]b?['\"]"
                    r"|\bgit (commit|mv|rm|apply)\b")
INTERRUPT = "[Request interrupted by user"
SYNTHETIC = "<synthetic>"  # the model of the replies Claude Code writes itself: API errors, usage limits
TOKENS = {"in": "input_tokens", "out": "output_tokens", "write": "cache_creation_input_tokens",
          "read": "cache_read_input_tokens"}
SENT = ("in", "write", "read")  # the input a reply is sent: its context
BIG_CONTEXT = 100_000  # tokens; a session past this re-reads a large context on every reply
IDLE = 15  # minutes; a longer gap between two messages of a session is a break, not work
PAUSE = 60  # minutes; a gap this long lets the prompt cache expire, so the next reply re-writes the context


def is_review_skill(name):
    """Whether a skill or slash command reviews a pull request: one of REVIEW_SKILLS, with or without the prefix
    of the plugin it comes from."""
    return str(name).split(":")[-1] in REVIEW_SKILLS


def records(path):
    """The parsed lines of a transcript and of its subagent transcripts."""
    for file in [path, *sorted(path.with_suffix("").glob("subagents/*.jsonl"))]:
        with file.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass


def listed(model):
    """The models.json entry of a model id: the longest listed id it starts with, so a dated id still matches."""
    return next((MODELS[m] for m in sorted(MODELS, key=len, reverse=True) if (model or "").startswith(m)), None)


def name(model):
    """A model's name on the page: from models.json, else its family (claude-haiku-5-5 -> Haiku), else the id."""
    found = listed(model)
    if found:
        return found["name"]
    family = re.match(r"claude-([a-z]+)", model or "")
    return family[1].capitalize() if family else (model or "Unknown")


def counts(usage, fields=TOKENS):
    """The tokens in a usage record, by kind."""
    return {kind: usage.get(field) or 0 for kind, field in fields.items()}


def add_tokens(totals, model, tokens):
    """Adds tokens by kind to a model's entry in totals."""
    entry = totals.setdefault(model, dict.fromkeys(TOKENS, 0))
    for kind in TOKENS:
        entry[kind] += tokens[kind]


def rounded(costs):
    return {model: round(usd, 4) for model, usd in costs.items()}


def price(usage):
    """What one reply cost in USD at the list prices in models.json: the model's fast prices in fast mode, its long
    prices when the prompt is over their limit. An unlisted model is priced as default_model."""
    model, n = listed(usage.get("model")) or MODELS[PRICING["default_model"]], counts(usage)
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    tokens = {"input": n["in"], "output": n["out"], "cache_read": n["read"],
              "cache_write_5m": n["write"] - hour, "cache_write_1h": hour}
    rates, long = model["prices"], model.get("long")
    if usage.get("speed") == "fast":
        rates = model.get("fast", rates)
    elif long and sum(n[kind] for kind in SENT) > long["over"]:
        rates = long
    return sum(n * rates[kind] for kind, n in tokens.items()) / 1e6


def measured():
    """{session id: {model id: {cost, tokens}}} for the sessions ~/.claude.json still holds: the last one in each
    folder. Claude Code counts every API call there, including the ones its transcripts leave out."""
    try:
        folders = json.loads(CLAUDE_STATE.read_text()).get("projects", {})
    except (OSError, ValueError):
        return {}
    return {folder["lastSessionId"]: {model: {"cost": use.get("costUSD") or 0, "tokens": counts(use, STATE_TOKENS)}
                                      for model, use in folder["lastModelUsage"].items()}
            for folder in folders.values() if folder.get("lastSessionId") and folder.get("lastModelUsage")}


def total(figures):
    return sum(f["cost"] for f in (figures or {}).values())


def settle(row, figures):
    """Gives a freshly read row Claude Code's figures: cost and tokens per model, with the subagent cost scaled by
    the same ratio. Only when they are at least the priced cost; lower ones are from a resumed run that counted
    only part of the session. A model none of the session's replies used shows as BACKGROUND."""
    if not figures or total(figures) < row["cost"]:
        return row
    replied = set(row["models"])
    models, tokens = defaultdict(float), {}
    for model, f in figures.items():
        shown = name(model) if name(model) in replied else BACKGROUND
        models[shown] += f["cost"]
        add_tokens(tokens, shown, f["tokens"])
    if row["cost"]:
        row["subagent_cost"] = round(row["subagent_cost"] * total(figures) / row["cost"], 4)
    row.update(models=rounded(models), cost=round(total(figures), 4), tokens_by_model=tokens, measured=figures,
               guessed={})
    return row


def moment(stamp):
    """An ISO time as transcripts and GitHub write it (UTC, ending in Z) as a datetime."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def local_day(stamp):
    """The day an ISO time falls on by this computer's clock, so a session just after midnight counts for that day
    and not for the day before in UTC."""
    return moment(stamp).astimezone().date().isoformat()


def gaps(stamps):
    """The minutes between the messages of a session."""
    times = sorted(moment(s) for s in stamps)
    return [(b - a).total_seconds() / 60 for a, b in zip(times, times[1:])]


def active_minutes(stamps):
    """Minutes of work in a session: the gaps between its messages, leaving out each gap longer than IDLE."""
    return round(sum(g for g in gaps(stamps) if g <= IDLE), 1)


def text_lines(text):
    """The number of lines in a piece of text an edit wrote or removed; 0 for none."""
    return len(text.splitlines()) if isinstance(text, str) else 0


def typed(text):
    """Whether you typed a text of a user message; Claude Code's own ones start with a tag or are an INTERRUPT."""
    return bool(text.strip()) and not text.lstrip().startswith(("<", INTERRUPT))


def repo_in(text):
    """The last folder under DEV_DIR that a path in the text names, None without one."""
    text = re.sub(r"~|\$HOME\b", str(Path.home()), text)
    named = re.findall(re.escape(str(DEV)) + r"/([\w.-]+)", text)
    return next((repo for repo in reversed(named) if (DEV / repo).is_dir()), None)


class Session:
    """Reads one transcript, with its subagent transcripts, into a ledger row."""

    def __init__(self, path):
        self.row = {"id": path.stem, "title": "", "prompt": "", "cwd": "", "start": "",
                    "review": False, "edits": False, "used": {}}
        self.usage, self.contexts = {}, {}  # by reply; contexts without the subagents' replies
        self.text, self.commands, self.branches, self.times = [], [], [], []
        self.lines = [0, 0]  # added, deleted
        self.repo = None  # the last one a tool call named
        self.prompts = self.interrupts = self.errors = self.compactions = 0
        for d in records(path):
            self.read(d)

    def count(self, kind, name):
        used = self.row["used"].setdefault(kind, {})
        used[name] = used.get(name, 0) + 1

    def read(self, d):
        """One transcript line: the session's facts, then a reply or a prompt. The summary Claude Code writes when
        it compacts the context is neither."""
        self.note(d)
        msg = d.get("message")
        if not isinstance(msg, dict):
            return
        self.place(d)
        content = msg.get("content")
        blocks = content if isinstance(content, list) else [{"type": "text", "text": content or ""}]
        if d.get("type") == "assistant":
            self.reply(msg, blocks, bool(d.get("isSidechain")))
        elif d.get("type") == "user" and not (d.get("isMeta") or d.get("isCompactSummary")):
            self.said(blocks, bool(d.get("isSidechain")))

    def note(self, d):
        """The lines that are not messages: the title, hooks that ran, compactions."""
        if d.get("type") == "ai-title":
            self.row["title"] = d.get("aiTitle", "")
        hook = d.get("attachment")
        if isinstance(hook, dict) and str(hook.get("type", "")).startswith("hook_") and hook.get("hookName"):
            self.count("hook", hook["hookName"])
        self.compactions += d.get("subtype") == "compact_boundary"

    def place(self, d):
        """When and where a message ran: its time, folder and branch."""
        row = self.row
        row["start"] = row["start"] or d.get("timestamp") or ""
        if d.get("timestamp") and not d.get("isSidechain"):
            self.times.append(d["timestamp"])
        row["cwd"] = row["cwd"] or d.get("cwd") or ""
        if d.get("gitBranch") and d["gitBranch"] not in self.branches:
            self.branches.append(d["gitBranch"])

    def reply(self, msg, blocks, side):
        """A reply: its usage, once per reply although it is written once per content block, and its tool calls.
        A SYNTHETIC reply ran no model, so it has no usage to count."""
        for b in blocks:
            if b.get("type") == "tool_use":
                self.tool(b.get("name"), b.get("input") or {})
        if msg.get("usage") and msg.get("model") != SYNTHETIC:
            self.usage[msg.get("id")] = {**msg["usage"], "model": msg.get("model"), "side": side, "repo": self.repo}
            if not side:
                self.contexts[msg.get("id")] = sum(counts(msg["usage"])[kind] for kind in SENT)

    def said(self, blocks, side):
        """A user message: its text, slash commands, failed tool results, and whether it was a prompt or a stop."""
        said = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        self.text += said
        for command in COMMAND.findall("\n".join(said)):
            self.count("command", command)
        self.errors += sum(b.get("type") == "tool_result" and bool(b.get("is_error")) for b in blocks)
        if any(INTERRUPT in t for t in said):
            self.interrupts += 1
        elif not side and any(typed(t) for t in said):
            self.prompts += 1

    def tool(self, name, args):
        """A tool call: what it used, and whether it edited files or reviewed a pull request."""
        row = self.row
        self.repo = repo_in(args.get("file_path") or args.get("command") or "") or self.repo
        if name == "Skill":
            self.count("skill", args.get("skill") or "?")
            row["review"] |= is_review_skill(args.get("skill"))
        elif name in ("Agent", "Task"):
            self.count("agent", args.get("subagent_type") or "general-purpose")
        elif name.startswith("mcp__"):
            self.count("mcp", name.split("__")[1])
        elif name == "Bash":
            command = args.get("command", "")
            self.commands.append(command)
            row["edits"] |= bool(WRITES.search(command))
            row["review"] |= bool(REVIEW.search(command))
        elif name in ("Edit", "Write", "NotebookEdit"):
            row["edits"] = True
            self.lines[0] += text_lines(args.get("new_string")) + text_lines(args.get("content"))
            self.lines[1] += text_lines(args.get("old_string"))

    def costs(self):
        """What the replies cost at list prices, and their tokens, by model name; guessed is by model id."""
        models, guessed, tokens = defaultdict(float), defaultdict(float), {}
        for usage in self.usage.values():
            model = usage["model"]
            models[name(model)] += price(usage)
            if not listed(model):
                guessed[model or name(model)] += price(usage)
            add_tokens(tokens, name(model), counts(usage))
        return {"models": rounded(models), "guessed": rounded(guessed), "cost": round(sum(models.values()), 4),
                "tokens_by_model": tokens,
                "subagent_cost": round(sum(price(u) for u in self.usage.values() if u["side"]), 4)}

    def repos(self):
        """The share of the cost per repo: a reply counts for the last repo a tool call named by then, else for the
        repo the session ran in."""
        shares = defaultdict(float)
        for usage in self.usage.values():
            shares[usage["repo"] or repo_of(self.row)] += price(usage)
        whole = sum(shares.values()) or 1
        return {repo: round(usd / whole, 4) for repo, usd in shares.items()}

    def context(self):
        """The sizes of the contexts that the replies were sent, in tokens."""
        sizes = list(self.contexts.values())
        return {"peak": max(sizes, default=0), "avg": sum(sizes) // max(len(sizes), 1), "compactions": self.compactions,
                "replies": len(sizes), "over200": sum(s > 200_000 for s in sizes)}

    def result(self):
        """The ledger row, or None when no model ran."""
        if not self.usage:
            return None
        said = "\n".join(self.text)
        named = "\n".join([*self.branches, said, *self.commands])
        self.row.update(
            prompt=next((t.strip()[:200] for t in self.text if typed(t)), ""), branches=self.branches,
            keys=list(dict.fromkeys(k.upper() for k in KEY_SHAPE.findall(named))),
            review=self.row["review"] or bool(REVIEW.search(said)), **self.costs(), repos=self.repos(),
            context=self.context(), lines=self.lines, pauses=sum(g > PAUSE for g in gaps(self.times)),
            active=active_minutes(self.times), end=max(self.times, default=self.row["start"]),
            prompts=self.prompts, interrupts=self.interrupts, errors=self.errors)
        return self.row


def record(path):
    """The SessionEnd hook's step: appends one session, with Claude Code's figures once ~/.claude.json names it
    (checked every second, up to WAIT). Appending is safe when sessions end at the same time; refresh folds the
    extra rows away later."""
    row = Session(path).result()
    if not row:
        return
    figures = None
    for _ in range(WAIT):
        figures = measured().get(row["id"])
        if figures:
            break
        time.sleep(1)
    settle(row, figures)
    DATA.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a") as out:
        out.write(json.dumps(row) + "\n")


def refresh():
    """Every session: the ledger's rows, updated from each transcript still on disk, with the larger of the
    figures the row kept and the ones ~/.claude.json holds now. Rewrites the ledger with one row per session (the
    newest), so it grows with sessions, not with reports."""
    rows = {}
    if LEDGER.exists():
        with LEDGER.open() as lines:
            for line in lines:
                if line.strip():
                    row = json.loads(line)
                    rows[row["id"]] = row
    found = measured()
    for path in sorted(PROJECTS.glob("*/*.jsonl")):
        row = Session(path).result()
        if row:
            kept = rows.get(row["id"], {}).get("measured")
            rows[row["id"]] = settle(row, max(kept, found.get(row["id"]), key=total))
    DATA.mkdir(parents=True, exist_ok=True)
    fresh = LEDGER.with_suffix(".tmp")
    fresh.write_text("".join(json.dumps(r) + "\n" for r in rows.values()))
    os.replace(fresh, LEDGER)
    return list(rows.values())


def cost(row):
    """A row recorded before costs were kept is priced as default_model with 1-hour cache writes."""
    if "cost" in row:
        return row["cost"]
    t = row["tokens"]
    return price({"input_tokens": t["in"], "output_tokens": t["out"], "cache_read_input_tokens": t["cache_read"],
                  "cache_creation_input_tokens": t["cache_write"],
                  "cache_creation": {"ephemeral_1h_input_tokens": t["cache_write"]}})


def models_of(row):
    """{model family: cost}; a row recorded before these were kept is all Unknown."""
    return row.get("models") or {"Unknown": cost(row)}


def repo_of(row):
    """The repo folder a session ran in: the first folder under DEV_DIR, else the last part of its path."""
    cwd = Path(row["cwd"] or "/")
    return cwd.relative_to(DEV).parts[0] if cwd.is_relative_to(DEV) and cwd != DEV else cwd.name or "/"
