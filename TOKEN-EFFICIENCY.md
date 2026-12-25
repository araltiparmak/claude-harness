# Token efficiency

Every turn sends the whole context again: the conversation, `CLAUDE.md` files, skill descriptions, MCP tool names. Keep it small, and measure with `/context` before and after a change.

Go through the list on a new machine, and again every few months. High impact cuts tokens on every turn of every session, or stops a large waste; low is a small or indirect saving. Optional items are a trade-off, the rest are recommended.

## Mindset

Less is more: a requirement you drop or a line you delete costs nothing now and nothing in every later session.

- **Negotiate the scope before you build** (high): ask which requirements can go. There is less to build now, and less code for later sessions to search and read.
- **Ask for the smallest change that solves the problem** (medium): push back on extra abstractions, options and changes made "while I am here".
- **Delete what nobody uses** (medium): dead code, old features, stale docs, finished experiments. Move projects you stopped working on out of `~/dev`.
- **Merge or close a PR before you open the next one** (medium): an open PR drifts into conflicts, needs its context read again later, and keeps a `/ship` or `/steward` watch running for up to 7 days.
- **Ask for the answer, not a report** (medium, optional): output tokens cost five times as much as input tokens.

## Setup, once per machine

- **Install with the native installer, and turn off the built-in plugins each update adds** (medium): `curl -fsSL https://claude.ai/install.sh | bash` updates itself (`claude doctor` shows `Auto-updates: enabled`). Homebrew and WinGet do not by default, and npm only if its global folder is writable. After an update, run `/plugin disable <name>@builtin` for what you do not use in the Built-in tab of `/plugin`, such as `cc-plugin-easel` (draws charts) or `cc-plugin-plugin-authoring` (writes mods).
- **Keep every repo under one folder, such as `~/dev`, and open new terminals there** (low, optional): Claude finds a project by name with one `ls ~/dev`.
- **Lower the auto-compact window** (medium, optional): later turns cost less, but the summary loses some detail. Set `"autoCompactWindow": 350000` in `~/.claude/settings.json` (in claude-harness, `HARNESS_PROFILE=work` sets it); the default is about 400,000 on current models. Leave auto-compact itself on, which is the default.

## CLAUDE.md files

- **Give each repo a `CLAUDE.md`, and keep every `CLAUDE.md` short** (high): `/init` writes a first draft. Keep the build and test commands, the folder layout and the rules the code does not show, and leave out what the code or the README already says. Long reference material goes in a doc, named by its path.
- **A short `~/dev/CLAUDE.md` as a map of your projects** (low, optional): name to folder, and which projects look alike. Every repo below it loads it too, so keep it a map, not rules.

## What loads into every session

Load a thing only where it is used: not installed is cheapest, then installed for one project (`--scope project` or `local`), then for the user, which every session pays for.

- **List what loads, and remove what you do not use** (high): `/context` shows the size of each part. `/worklog context`, from the [worklog](https://github.com/araltiparmak/worklog) skill, also shows how often recent sessions used each item and the setting or command that turns it off.
- **Prefer a CLI to an MCP server** (high): a server adds its tool names and instructions to every session, a CLI costs nothing until it runs. `gh` instead of the GitHub MCP, `cf` instead of a Cloudflare MCP, `aws`, `supabase`, or a small skill that calls the web API, such as `sonar` in claude-harness instead of the SonarQube MCP.
- **Keep user-scope MCP servers at zero** (high): add a server only in the repo that needs it, from its folder: `claude mcp add --scope project <name> ...`. Playwright MCP returns large page snapshots, so it belongs only in repos that test a UI. `/mcp` turns a server off for the current project.
- **Turn off what claude.ai syncs and you do not use** (low, optional): start with connectors and plugins. Unused skills save little: on one machine, 15 of them were 2.6% of the context and under 2% of the cost. All of it stays in claude.ai chats.
  - Connectors: `"deniedMcpServers": [{"serverName": "claude.ai Gmail"}]`, with the name `/mcp` shows, or `"disableClaudeAiConnectors": true` for all. Disconnecting one on claude.ai removes it there too.
  - Skills: `"skillOverrides": {"docx": "off"}`; `"user-invocable-only"` keeps `/name`, `"name-only"` drops the description. This works for your own skills too, but not for plugin skills. Keep `computer-use` and the browser skills if Claude should use the desktop or a browser.
  - Plugins: `claude plugin disable <name>@synced --scope user`. To have it on every computer with claude-harness, copy its line into `enabledPlugins` in `claude/settings.json`.
- **Look for an MCP server that loads twice** (medium): one service at two addresses, such as the Notion connector plus a local Notion server. Keep one. Claude Code itself skips a plugin or connector with the same address as a server you added.
- **Install plugins and skills only in the project that uses them** (medium): `claude plugin install <name> --scope project` from its folder; a skill goes in its `.claude/skills`. Check `claude plugin list` every month, and remove or disable what went unused.
- **Keep skill descriptions lean** (low): one trigger phrase per case, no synonyms; a description too short to fire costs more than its tokens. A skill you always type by name gets `disable-model-invocation: true`, which keeps its description out of context.
- **Before you add a plugin, MCP server or skill, ask three questions** (medium): is there a CLI? Which single project needs it? What does `/context` show before and after?

## Settings

- **Opus at medium effort by default; change model or effort between tasks** (high): `/effort high` for hard debugging or design, Sonnet with `/model` for quick questions. Each model has its own cache, so the first turn after `/model` reads the whole context again: switch at the start of a task.
- **Deny reads of build output, caches and lock files** (medium): `node_modules`, `dist`, `.next`, `coverage`, `.terraform`, `.terragrunt-cache` and lock files, at any depth. The rules also stop shell commands such as `cat`, so a project check that needs these files belongs in a script. No allow rule lifts a deny: to show Claude such a file, type `! head -50 yarn.lock` in the prompt.
- **Give a custom search agent `model: haiku`** (low, optional): subagents otherwise run on the session's model.

## Habits

- **Start Claude in the repo you work on** (high): not in `~/dev` or `~`. Only that project's `CLAUDE.md`, skills, settings, plugins and MCP servers load, and searches cover fewer files.
- **Stay with a task until it is done, then `/clear`** (high): every turn pays for the whole context, so fewer and fuller turns cost less. Give the full task up front, put all feedback in one message, and answer while the cache is warm: one hour on a subscription, 5 minutes on an API key or usage credits.
- **`/compact` with a focus note before the context is full, or before a long break** (medium, optional): after the break the cache is gone, and the summary itself reads the whole history at the full price. Claude Code compacts a large idle session on its own (`idleCompaction`).
- **Name the file in your prompt** (medium, optional): a path or `@file` saves the search turns.
- **Use a subagent for broad searches and noisy output** (medium): only its summary comes back. It starts with no context, so use it when the output would otherwise stay in your session.
- **Keep CI fast, and quiet when it fails** (medium, optional): each check on a run is a turn, and a failing job can print thousands of log lines. Print only the failing tests and the error.
- **Measure** (low): `/context` (what fills it now), `/cost` and the status line (spend), `/insights` (recent sessions). `codeburn` and `agentsview` (Homebrew) break the logs in `~/.claude/projects/` down by task, model and project.
