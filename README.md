# claude-harness

[![check](https://github.com/araltiparmak/claude-harness/actions/workflows/check.yml/badge.svg)](https://github.com/araltiparmak/claude-harness/actions/workflows/check.yml)

A Claude Code setup as code: a set of skills, settings and global instructions, and one script that installs and updates all of it, along with skills from elsewhere.

## How it fits together

```mermaid
flowchart LR
  H["claude-harness<br/>(this repo, public)"]
  P["optional second<br/>skills repo"]
  S["repos listed in<br/>external-skills.txt"]
  U(["scripts/update/update.sh"])
  C["~/.claude<br/>skills/ · settings.json · CLAUDE.md"]
  H --> U
  P --> U
  S --> U
  U --> C
  classDef repo fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a8a
  classDef private fill:#ede9fe,stroke:#7c3aed,stroke-width:2px,color:#4c1d95
  classDef external fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f
  classDef script fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
  classDef target fill:#ffe4e6,stroke:#e11d48,stroke-width:2px,color:#881337
  class H repo
  class P private
  class S external
  class U script
  class C target
  linkStyle default stroke:#64748b,stroke-width:2px
```

`update.sh` pulls this repo and the optional second one, then:

- **Skills:** symlinks every skill into `~/.claude/skills/`, so a pull is all an update needs.
- **Settings:** builds `~/.claude/settings.json` from [`claude/settings.json`](claude/settings.json) plus an optional overlay from the second repo, so private values stay out of this one. If Claude Code or you changed the live file since the last run, the script prints the difference and leaves the file alone, so no setting is lost silently. The model and effort level are the exception: `/model` and `/effort` write them during normal use, so the next run puts back the repo's model and the model's default effort.
- **Global instructions:** links `~/.claude/CLAUDE.md` to [`claude/CLAUDE.md`](claude/CLAUDE.md).
- **Skills from other repos:** [`external-skills.txt`](external-skills.txt) lists one skill per line: the repo's URL, a space, and the skill's name. The script clones each repo into `~/.cache/claude-harness/repos`, pulls it on later runs, and links the listed skills. Delete a line and the next run unlinks that skill; once no line names a repo, its clone is deleted too. A line of any other shape makes the script warn and leave the external links as they were.

[`TOKEN-EFFICIENCY.md`](TOKEN-EFFICIENCY.md) records how plugins, MCP servers, skills and habits are kept cheap in tokens.

## The setup

[`claude/settings.json`](claude/settings.json): auto mode; Terraform and Terragrunt `apply`/`destroy`, secrets (not `.env.example`) and large generated files denied; Opus at its default effort, with Sonnet as the fallback. The `cc-status` hooks need iTerm2; with another terminal, delete those and keep the `SessionEnd` one that adds each session to the [worklog](skills/worklog/README.md) ledger.

## Skills

Skills sit in group folders; `update.sh` links each one into `~/.claude/skills/` by its own name. A folder with a `SKILL.md` is a skill, a folder without one is a group.

### Work

| Skill | What it does |
|---|---|
| [diagram](skills/work/diagram/SKILL.md) | Draws technical diagrams (architecture with AWS icons, message chains, sequence, ER, state, flow) as SVG and PNG with Mermaid and D2, plain or hand-drawn (whiteboard style), for PRs and docs |
| [dev-log](skills/work/dev-log/SKILL.md) | Logs an important input (a decision, a requirement, an answer, a constraint, a link) to one file, `~/dev/docs/dev-log/general.md`, and reads it back |
| [epic-coordinator](skills/work/epic-coordinator/SKILL.md) | Runs an epic that spans several repos, typed by name only, on Sonnet. `new` writes `epic.json` for an epic that `epic-page` created. A run checks every epic PR, passes blockers to the repo sessions, and writes the task status and the used price (from `worklog`) to the page. `start` and `stop` load a launchd job that checks every 30 minutes in working hours and calls the model only on a change. `cost` shows the cost table. |
| [epic-page](skills/work/epic-page/SKILL.md) | The house style for epic and ticket Artifact pages: hero with epic key, driver and estimate, business value, big picture with a plain PM summary, scope with Later, tasks with acceptance criteria and a status any editor sets, dependencies, decisions, open questions with answer boxes, PRs and environments. Creates a new epic (folder, notes, page). A small edit, such as a status or an answer, skips the build rules in `build.md`; `check-page.py` checks the links, statuses and tasks before a publish. Team facts live in the epic notes (`epic.md`) outside the repo |

### Show

| Skill | What it does |
|---|---|
| [mindmap](skills/show/mindmap/SKILL.md) | Turns a Markdown outline into an interactive mind map (HTML) and a PNG with markmap, for topic trees and study maps |
| [slides](skills/show/slides/SKILL.md) | Builds presentation decks (PNG slides or a presentable HTML page) from a JSON spec for a company-wide audience: summary, KPIs, trends, before and after, next steps, or bold one-message slides on bright colour |
| [trailer](skills/show/trailer/SKILL.md) | Builds a movie-themed HTML slide deck as an Artifact: dark field with soft glows and scan lines, six pastel themes, a gate-vs-guardrail picture and a rolling film-credits ending |

### Dev

| Skill | What it does |
|---|---|
| [mobile-app](skills/dev/mobile-app/SKILL.md) | Recommends the default stack for a new Expo + React Native + TypeScript app, one decision at a time |
| [react-app](skills/dev/react-app/SKILL.md) | Scaffolds a React + Vite + TS + Tailwind prototype via `cra`, ready for Vercel or Cloudflare (`pnpm ship` checks and deploys), and builds v1 (user-invoked: `/react-app`) |
| [sonar](skills/dev/sonar/SKILL.md) | Reads a PR's SonarQube Cloud findings (issues and hotspots) from the web API, one line each, and fixes them |

### Worklog

| Skill | What it does |
|---|---|
| [worklog](skills/worklog/SKILL.md) | Measures how you use Claude Code (tips, tokens, context, session quality, the most expensive sessions) and what the work was (Jira tickets with outcomes, time and cost, pull requests, reviews), from a `SessionEnd` ledger; `share` publishes the page as a private Artifact link; `context` lists every skill, plugin and MCP server that loads into each session, with its token cost, how often recent sessions used it and where to turn it off (user-invoked: `/worklog`) |

### Todo

| Skill | What it does |
|---|---|
| [todo](skills/todo/SKILL.md) | Adds an item to the current project's `todo.md` checklist, or ticks one off |

## Use these skills

Install any of the skills above with [skills.sh](https://skills.sh):

```bash
npx skills@latest add araltiparmak/claude-harness
```

`react-app` ships its own scaffolder, [`cra.sh`](skills/dev/react-app/cra.sh). It needs Node 24, and creates projects in the folder named by `CRA_DIR` (default `~/dev`).

## Install the whole setup

```bash
git clone https://github.com/araltiparmak/claude-harness.git
claude-harness/scripts/update/update.sh
npm i -g ccstatusline   # the status line command in claude/settings.json
```

Plugins are installed by hand: `claude plugin install frontend-design@claude-plugins-official`, and a plugin only one project uses with `--scope project` from that project's folder. An optional one, such as `claude plugin install design@anthropic-plugin-directory`, needs its `enabledPlugins` line in the private overlay, or `update.sh` reports it as a change outside the repo. A plugin from another marketplace declares that marketplace in the project too, so it stays out of the global settings. For Cloudflare: `claude plugin marketplace add cloudflare/skills --scope project`, then `claude plugin install cloudflare@cloudflare --scope project`. Leave Matt Pocock's `mattpocock-skills` plugin uninstalled; `external-skills.txt` already links his skills, and the plugin would load them twice.

A second skills repo is optional: point `PRIVATE_DIR` at a checkout (default `~/dev/private-skills`), and set `PRIVATE_URL` to clone it when the folder is missing. Without either, the second repo is skipped; this repo and the skills in `external-skills.txt` are still installed.

To leave skills off a machine, set `SKIP_SKILLS` to group or skill names separated by spaces, for example `export SKIP_SKILLS="dev mindmap"` in `~/.zshrc`. `update.sh` then links none of them, removes their old links, and prints a `skipped` line for each.

[`scripts/ci-jobs/ci-jobs.py`](scripts/ci-jobs/ci-jobs.py) lists the CircleCI jobs of your open pull requests and approves the on-hold approval jobs that its config names, by the id that the list shows or at a prompt; `ci-jobs.py serve` opens the same list as a local dashboard with Approve buttons. Copy `ci-jobs.example.json` to `ci-jobs.json` in the same folder (git ignores it) and fill in the job names and, optionally, your Jira site. It needs `CIRCLECI_TOKEN` and a signed-in `gh`.

`scripts/check/check.sh` checks the repo's consistency and runs in CI on every push, where the slides examples are also built.

## License

[MIT](LICENSE)
