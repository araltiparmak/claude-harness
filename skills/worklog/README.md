# worklog

A monthly look at how you work with Claude Code, and what the work was. It reads the session records Claude Code
keeps on your computer, your pull requests (`gh`) and your Jira issues (the Jira REST API), and writes one HTML page.

It is for learning about your own habits: where tokens go, which sessions went smoothly, and what you delivered.
It is not a way to compare people. Costs are estimates at API list prices (see [Cost](#cost)), and time is an
estimate from message times, so both vary with how a person works, not only with how much they do.

## What you get

`/worklog` writes `report.html`, your page:

- **Using Claude well**: tips that appear when a measure crosses a rule-of-thumb line, the measures themselves,
  and your 10 most expensive sessions with their peak context, prompts, interrupts and failed tool calls.
- **The work**: sessions sorted into Jira tickets (with their child tickets), pull requests without a ticket, other
  work and code reviews, each with active time and cost; a one-line outcome per ticket.
- **Tokens and context**: context sizes, the peak of each session, tokens per model and cost per day.
- **Misc**: the skills, MCP servers and subagents the sessions used, and the skills, plugins and MCP servers that
  load into sessions but were not used in the last 90 days, each with its tokens per session and its estimated
  cost in the period: its share of each session's average context, times what the session paid to read and write
  cached context.

`/worklog share` writes the same page, and Claude then publishes all of it as a private Artifact link for other
readers (a manager, a review document). The script only writes the page; it never publishes it.

`/worklog context [days]` prints a table of every skill, plugin and MCP server that loads into a session: the
tokens it adds, how often the sessions of the last 90 days (or `days`) used it, and the setting or command that turns
each unused one off. An item added in the last 14 days is marked `new` and does not count as unused, a renamed skill
counts the uses of its old name, and a plugin's row includes its MCP servers. The Misc list follows the same rules.

## Setup

Needs macOS or Linux, Python 3.9 or newer, and git. `gh` and a Jira API token are optional; without them the page
has no pull requests or ticket names.

The report reads only Jira tickets with the `non-personal-data` label, the same rule as the jira-connect plugin. A
ticket can have other labels too. A ticket without that label shows on the page by its key only: no summary, no
type, and no parent, so a sub-task without the label gets its own box. Searches ask Jira only for labelled tickets.

1. Put this folder at `~/.claude/skills/worklog` (copy it, or link it from a clone).
2. For Jira, make an API token at https://id.atlassian.com/manage-profile/security/api-tokens and export it in
   your shell profile as `JIRA_API_TOKEN`, so Claude Code sees it. For GitHub, run `gh auth login`.
3. Run setup in a separate terminal window (not after `!` inside Claude Code, which gives it no input):

   ```sh
   python3 ~/.claude/skills/worklog/worklog.py setup
   ```

   It asks for your Jira site and email and tests the login. It finds your ticket prefixes from the Jira issues
   assigned to you in the last 90 days, and it asks for the folder that holds your repos. It writes
   `~/.config/worklog.json`, keeping any key it does not ask about. Then it offers to add the SessionEnd hook and
   `"cleanupPeriodDays": 90` to `~/.claude/settings.json`, and runs `check`. Run it again to change an answer;
   each question shows the current value, and an empty line keeps it.

`python3 ~/.claude/skills/worklog/worklog.py check` prints one line per part of the setup at any time.

### Settings by hand

Setup writes the first four keys of `~/.config/worklog.json`. Add the others by hand. Every key is optional; a
key you leave out keeps its default from `settings.json`:

```json
{"jira_url": "https://yourcompany.atlassian.net", "jira_email": "you@yourcompany.com", "jira_prefixes": ["ABC"],
 "dev_dir": "~/code", "ignore_keys": ["ABC-123"], "exclude_repos": ["my-side-project"], "tooling_repos": ["dotfiles"]}
```

| Key | What it is |
|---|---|
| `jira_url` | Your Jira Cloud site; ticket keys link to `<jira_url>/browse/<key>` |
| `jira_email` | The email you log in to Jira with |
| `jira_prefixes` | Every Jira project whose keys you use, such as `ABC` for `ABC-123`; support projects too |
| `dev_dir` | The folder that holds your repos; the data goes to `<dev_dir>/worklog` |
| `ignore_keys` | Keys that are never a ticket, such as the example keys in your skills and docs |
| `exclude_repos` | Repos (folder or GitHub name) the report leaves out |
| `tooling_repos` | Repos of your own tools, such as your Claude Code setup; their sessions with no ticket go to Tooling, not Other work |
| `jira_in_progress` | The name of the status your Jira uses for work in progress |

The hook that setup adds, if you prefer to add it yourself:

```json
{
  "cleanupPeriodDays": 90,
  "hooks": {
    "SessionEnd": [{"hooks": [{"type": "command", "command": "python3 $HOME/.claude/skills/worklog/worklog.py record"}]}]
  }
}
```

It records each session when it ends; the 90 days keep transcripts long enough for the report to catch sessions
the hook missed.

## Use

| In Claude Code | In a shell (no model) | What it does |
|---|---|---|
| `/worklog` | `worklog.py report` | This month, your page |
| `/worklog week` | `worklog.py report week` | This week, Monday to today |
| `/worklog last-month` | `worklog.py report last-month` | Last month |
| `/worklog 2026-09-01` | `worklog.py report 2026-09-01` | From that day to today |
| `/worklog share` | `worklog.py report`, without publishing | This month, your page, published as a private Artifact link |
| `/worklog context` | `worklog.py context` | What loads into your sessions, and what the last 90 days did not use (`context 30` looks at 30) |

`/worklog` also asks Claude to sort the sessions the rules could not place, and to write the one-line outcome per
ticket. For that it shows Claude:

- each of those sessions: day, repo, branches, cost, title and the first 150 characters of its prompt
- each ticket: key, summary, cost and child tickets, and when a note is due also the current note, the hours, the
  repos, and the titles of its pull requests and sessions
- the other Jira issues you had in progress on those days, or that were assigned to you and updated: key and summary

A session that Claude looked at and left in Other work does not come back on the next run, and a ticket's titles come
back only when they changed. When there is nothing to decide, it writes the report at once and shows Claude only the
lines the report prints. The shell command reuses what Claude saved before and runs no model.

## How a session finds its ticket

The first rule that matches wins:

1. A ticket key in the branch name, in what you typed, in the shell commands Claude ran, or in the session title.
2. A pull request from the session's branch whose title, description or commits name a key (also pull requests
   opened before the period). A branch that you renamed later, or made a new branch from (`git checkout -b`),
   also counts for the pull request from the new branch; `git reflog` tells. `main`, `master` and `develop` do
   not count this way, because every branch starts from one of them.
3. A pull request that holds the commits you made in that repo while the session ran (`git log`, then `gh`).
4. A review session (`gh pr review`, `/code-review`, `/pr-review`) counts for code reviews.
5. A ticket Claude chose with `/worklog` (saved in `mapped.json`); the page marks these.
6. A session in one of the `tooling_repos` counts for Tooling.
7. Everything else is Other work.

A child ticket counts for its parent: a sub-task for its parent, a story for its epic, and a ticket for the parent saved with `worklog.py parent CHILD PARENT` when Jira does not give it. Naming the key in the branch, or in your first prompt, is the surest way.

## The measures

| Measure | How it is counted | Tip when |
|---|---|---|
| Cache hit rate | Cache reads over all input tokens | under 85% |
| Cost past 100k context | Cost of sessions whose largest reply context passed 100k tokens | over 50% |
| Cost in subagents | Cost of the replies made by subagents | over 30% |
| Cost in sessions that changed nothing | Sessions with no file edit (an edit tool, or a shell command such as `sed -i` or `git commit`) and no review | over 25% |
| Sessions you interrupted | Sessions with at least one "Request interrupted by user" | over 20% |
| Replies past 200k context | Replies sent with more than 200k tokens of context, over all replies | over 10% |
| Sessions with a break | Sessions with a gap of more than an hour between two messages (the cache expired) | 3 or more |
| Sessions that changed model | Sessions whose main replies switched model, which re-writes the cache | 3 or more |
| Sessions compacted | Sessions where the context was compacted | 3 or more |

Two more measures show on the page without a tip: lines added and deleted by `Edit` and `Write` calls (code
written through Bash is not counted), and output tokens per prompt.

Tips need at least 5 sessions. The lines and the advice are in `TIPS` in `habits.py`.

Active time adds up the gaps between a session's messages and leaves out every gap over 15 minutes. Sessions that
run side by side add up, so the total can be more than the hours on the clock.

## Cost

A session's cost and tokens are Claude Code's own figures when `~/.claude.json` still holds them. Claude Code
keeps there the figures of the last session in each folder, written about a second after the session ends, and
they count API calls the transcripts leave out: 3 to 9% more cost in the Opus and Fable sessions compared. The
SessionEnd hook waits up to 30 seconds for them, and every report takes the ones still there. The subagent cost
is scaled by the same ratio. A model that Claude Code's figures name but none of the session's replies used is
Claude Code's own work and shows as Background.

A session without those figures is priced from its transcript's tokens at the list prices in `models.json`:

| Key | What it is |
|---|---|
| `models` | Per model id: the name on the page, its colour (`1` to `3`; a model without one is grey), `prices` in USD per million tokens (input, output, cache read, 5-minute and 1-hour cache write), `fast` prices for a model that has fast mode, and `long` prices for one that charges more when the prompt is `over` that many tokens. An id that starts with a listed one, such as a dated id, takes its entry |
| `default_model` | How an unlisted model is priced. The page's total then says how much of it is guessed, and for which models |

The list holds Opus and Sonnet 5.5 and 5.6, Haiku 5.5 and Fable 5.2. When a new model comes out, add its id and
prices to `models`.

## Data

Everything stays in `<dev_dir>/worklog` on your computer: `sessions.jsonl` (one row per session, including the
first 200 characters of your first prompt), `jira.json` (issue names), `commits.json` (the pull requests your
commits belong to), `mapped.json` and `notes.json` (what Claude saved), `noted.json` (which titles Claude saw
for a note), `in_progress.json` (the issues you had in progress on past days), `pulls.json` (the last pull requests
fetched, which the report reuses for 15 minutes), and the page. Jira keys that Jira does not know stay in
`jira.json` for 30 days, so they are not asked again on each run. Nothing is sent anywhere but what `/worklog` shows
Claude (see [Use](#use)), unless you run `/worklog share` and publish the link.

## Files

`worklog.py` (the commands), `tickets.py` (sorts sessions and pull requests into tickets, and caches Jira
issues), `habits.py` (measures and tips), `usage.py` (what the sessions used, and what loaded unused),
`store.py` (the data files), `configure.py` (the `setup` and `check` commands), `ledger.py` (reads and prices
sessions), `page.py` and `report.html` (the page), `github.py` and `jira.py` (fetching; each runs on its own),
`inventory.py` (the skills, plugins and MCP servers that load into a session, and their tokens), `context.py` (the
`context` table, and what counts as unused), `settings.py` and `settings.json` (settings), `models.json` (models and
prices). The tests are `test_<module>.py`, with shared helpers in `testkit.py`; run them all with
`python3 -m unittest discover`.
