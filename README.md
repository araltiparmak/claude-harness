# claude-harness

[![check](https://github.com/araltiparmak/claude-harness/actions/workflows/check.yml/badge.svg)](https://github.com/araltiparmak/claude-harness/actions/workflows/check.yml)

A Claude Code setup as code: a set of skills, settings and global instructions, and one script that installs and updates all of it.

## How it fits together

```mermaid
flowchart LR
  H["claude-harness<br/>(this repo, public)"]
  D["diagram, trailer, worklog<br/>(skills with their own repo)"]
  U(["scripts/update/update.sh"])
  C["~/.claude<br/>skills/ · settings.json · CLAUDE.md"]
  H --> U
  D --> U
  U --> C
  classDef repo fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a8a
  classDef script fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
  classDef target fill:#ffe4e6,stroke:#e11d48,stroke-width:2px,color:#881337
  class H,D repo
  class U script
  class C target
  linkStyle default stroke:#64748b,stroke-width:2px
```

`update.sh` pulls this repo, [diagram](https://github.com/araltiparmak/diagram), [trailer](https://github.com/araltiparmak/trailer) and [worklog](https://github.com/araltiparmak/worklog), which it clones beside this one the first time, then:

- **Skills:** symlinks every skill into `~/.claude/skills/`, so a pull is all an update needs. Skills from anywhere else are left alone.
- **Settings:** puts the entries of [`claude/settings.json`](claude/settings.json) into `~/.claude/settings.json` and leaves every other entry there alone. If one of its own entries was changed in the live file since the last run, the script names it and writes nothing, so no setting is lost silently. The model is the exception: `/model` writes it during normal use, so the next run puts back the repo's model.
- **Global instructions:** links `~/.claude/CLAUDE.md` to [`claude/CLAUDE.md`](claude/CLAUDE.md).

[`TOKEN-EFFICIENCY.md`](TOKEN-EFFICIENCY.md) records how plugins, MCP servers, skills and habits are kept cheap in tokens.

## The setup

[`claude/settings.json`](claude/settings.json): auto mode; Terraform and Terragrunt `apply`/`destroy` (also through the `ta`, `tga` and `tg` aliases of [terminal-aliases](https://github.com/araltiparmak/terminal-aliases), which Claude's shell loads too), secrets (`.env` files but not `.env.example`, Terraform state, and the AWS, SSH, `gh`, npm and pnpm logins) and large generated files denied; Opus at its default effort, with Sonnet as the fallback. The `cc-status` hooks need iTerm2; with another terminal, delete those and keep the `SessionEnd` one that adds each session to the [worklog](https://github.com/araltiparmak/worklog) ledger.

## Skills

Skills sit in group folders; `update.sh` links each one into `~/.claude/skills/` by its own name. A folder with a `SKILL.md` is a skill, a folder without one is a group.

### Work

| Skill | What it does |
|---|---|
| [dev-log](skills/work/dev-log/SKILL.md) | Logs an important input (a decision, a requirement, an answer, a constraint, a link) to one file, `~/dev/docs/dev-log/general.md`, and reads it back |
| [epic](skills/work/epic/SKILL.md) | Runs an epic that spans several repos, typed by name only, on Sonnet. `new` writes `epic.json` for an epic that `epic-page` created. `dispatch` starts a background session for each repo of the tasks you pick, at most three at once. A run checks every epic PR, passes blockers to the repo sessions, and writes the task status and the used price (from `worklog`) to the page. `start` and `stop` load a launchd job that checks every 30 minutes in working hours and calls the model only on a change. `cost` shows the cost table. |
| [epic-page](skills/work/epic-page/SKILL.md) | The house style for epic and ticket Artifact pages: hero with epic key, driver and estimate, business value, big picture with a plain PM summary, scope with Later, tasks with acceptance criteria and a status any editor sets, dependencies, decisions, open questions with answer boxes, PRs and environments. Creates a new epic (folder, notes, page). A small edit, such as a status or an answer, skips the build rules in `build.md`; `check-page.py` checks the links, statuses and tasks before a publish. Team facts live in the epic notes (`epic.md`) outside the repo |

### Show

| Skill | What it does |
|---|---|
| [diagram](https://github.com/araltiparmak/diagram) | In its own repo. Draws pictures that explain software architecture to senior engineers, for technical docs, a PR, a design document or a page that another skill builds. SVG and PNG, with AWS icons, hand-drawn by default or clean |
| [slides](skills/show/slides/SKILL.md) | Builds presentation decks (PNG slides or a presentable HTML page) from a JSON spec for a company-wide audience: summary, KPIs, trends, before and after, next steps, or bold one-message slides on bright colour |
| [trailer](https://github.com/araltiparmak/trailer) | In its own repo. Builds an HTML slide deck that plays like a movie trailer, in one of four themes, each with its own typeface and a live scene behind the slides ([demo](https://araltiparmak.github.io/trailer/)) |

### Dev

| Skill | What it does |
|---|---|
| [mobile-app](skills/dev/mobile-app/SKILL.md) | Recommends the default stack for a new Expo + React Native + TypeScript app, one decision at a time |
| [react-app](skills/dev/react-app/SKILL.md) | Scaffolds a React + Vite + TS + Tailwind prototype via `cra`, ready for Vercel or Cloudflare (`pnpm ship` checks and deploys), and builds v1 (user-invoked: `/react-app`) |
| [retro](skills/dev/retro/SKILL.md) | Looks back at a session or a PR, finds what went wrong, and names the cheapest check, rule or doc that would have caught it; changes nothing until you pick (user-invoked: `/retro`) |
| [sonar](skills/dev/sonar/SKILL.md) | Reads a PR's SonarQube Cloud findings (issues and hotspots) from the web API, one line each, and fixes them |

### Worklog

| Skill | What it does |
|---|---|
| [worklog](https://github.com/araltiparmak/worklog) | In its own repo. Measures how you use Claude Code (tips, tokens, context, session quality, the most expensive sessions) and what the work was (Jira tickets with outcomes, time and cost, pull requests, reviews), from a `SessionEnd` ledger; `share` publishes the page as a private Artifact link; `context` lists every skill, plugin and MCP server that loads into each session, with its token cost, how often recent sessions used it and where to turn it off (user-invoked: `/worklog`) |

### Todo

| Skill | What it does |
|---|---|
| [todo](skills/todo/SKILL.md) | Adds an item to the current project's `todo.md` checklist, or ticks one off |

[`archive/`](archive) keeps skills that are not installed. To bring one back, move its folder into `skills/`, add its row here and run `update.sh`.

## Use these skills

Install any of the skills above with [skills.sh](https://skills.sh):

```bash
npx skills@latest add araltiparmak/claude-harness
npx skills@latest add araltiparmak/diagram
npx skills@latest add araltiparmak/trailer
npx skills@latest add araltiparmak/worklog
```

`react-app` ships its own scaffolder, [`cra.sh`](skills/dev/react-app/cra.sh). It needs Node 24, and creates projects in the folder named by `CRA_DIR` (default `~/dev`).

## Install the whole setup

```bash
git clone https://github.com/araltiparmak/claude-harness.git
claude-harness/scripts/update/update.sh
npm i -g ccstatusline   # the status line command in claude/settings.json
```

Plugins are installed by hand: `claude plugin install frontend-design@claude-plugins-official`, and a plugin only one project uses with `--scope project` from that project's folder. A plugin from another marketplace declares that marketplace in the project too, so it stays out of the global settings. For Cloudflare: `claude plugin marketplace add cloudflare/skills --scope project`, then `claude plugin install cloudflare@cloudflare --scope project`.

Machines can differ. The first run of `update.sh` in a terminal asks which profile the machine has, `home` or `work`, and saves the answer in `~/.claude/.harness/profile`. Later runs do not ask. To change it, name the other one: `update.sh home`. The profile's file goes on top of [`claude/settings.json`](claude/settings.json):

- `work`: [`work.json`](claude/profiles/work.json) saves tokens. It compacts the context at 350,000 tokens. The skills in [`work.skip-skills`](claude/profiles/work.skip-skills) are left out.
- `home`: [`home.json`](claude/profiles/home.json) puts quality first. It runs Opus at high effort and leaves the compaction window at Claude Code's default. The entry names the Opus version, so change it when `opus` moves to a new one.

Each profile also sets `HARNESS_PROFILE` for Claude's sessions, and [`claude/CLAUDE.md`](claude/CLAUDE.md) reads it: a new project uses npm on `work` and pnpm elsewhere. In an existing repo, its lockfile or `packageManager` field decides.

To leave more skills off one machine, set `SKIP_SKILLS` to group or skill names separated by spaces, for example `export SKIP_SKILLS="dev slides"` in a shell file of that machine only, such as `~/.zshrc.local`. `update.sh` then links none of them, removes their old links, and prints a `skipped` line for each.

[`scripts/ci-jobs/ci-jobs.py`](scripts/ci-jobs/ci-jobs.py) lists the CircleCI jobs of your open pull requests and approves the on-hold approval jobs that its config names, by the id that the list shows or at a prompt; `ci-jobs.py serve` opens the same list as a local dashboard with Approve buttons. Copy `ci-jobs.example.json` to `ci-jobs.json` in the same folder (git ignores it) and fill in the job names and, optionally, your Jira site. It needs `CIRCLECI_TOKEN` and a signed-in `gh`.

[`scripts/auto-review/auto-review.py`](scripts/auto-review/README.md) reviews the open pull requests that wait for you as a code owner, with your own `pr-review` skill on Sonnet, and posts the review or the approval from your account. A launchd job runs it on weekdays.

`scripts/check/check.sh` checks the repo's consistency and runs in CI on every push, where the slides examples are also built.

## License

[MIT](LICENSE)
