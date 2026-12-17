# Token efficiency

Everything that loads at session start costs tokens on every turn: tool schemas, skill descriptions, `CLAUDE.md`, plugin hooks. Keep that small, and measure with `/context` before and after a change.

## Rule of thumb

Load a thing only where it is used. Scope order, from cheapest to most expensive:

1. Not installed.
2. Installed for one project (`--scope project` or `local`).
3. Installed for the user (every session pays).

## Checklist

Run through it on a new machine, and again every few months.

- [ ] Keep Claude Code current. The native installer updates itself unless `DISABLE_AUTOUPDATER` is set (`claude doctor` shows `Auto-updates: enabled`); `claude update` updates now. Releases cut tokens (MCP tools, for example, now load as names, and a tool's schema only when Claude calls it), but they also add built-in plugins. After an update, open `/plugin`, tab Built-in, and turn off what you do not use, such as `cc-plugin-easel` (a tool that draws charts) or `cc-plugin-plugin-authoring` (a skill for writing mods): `/plugin disable <name>@builtin`.
- [ ] Run `/context-report` and remove what it lists as unused, in the place its last lines name for that kind.
- [ ] Turn off the claude.ai skills you never use, for example `docx` and `pptx` if you never make Office files: `"skillOverrides": {"docx": "off", "pptx": "off"}`. Claude Code stops loading them; claude.ai chats keep them. Keep `computer-use` and the browser skills if Claude should use the desktop or a browser.
- [ ] Turn off the claude.ai connectors Claude Code does not need: `"deniedMcpServers": [{"serverName": "claude.ai Gmail"}]`, with the name `/mcp` shows. The connector stays in claude.ai chats. `"disableClaudeAiConnectors": true` turns off all of them; `/mcp` turns one off in one project.
- [ ] Look for an MCP server that loads twice: one service from two places, each adding its own tools. For example, a plugin that brings the GitHub MCP server, plus the same server added by hand with `claude mcp add`; or the Notion connector from claude.ai, plus a local Notion server. In `/mcp` or `/context-report`, that shows as two entries for one service. Keep one.
- [ ] Move a skill only one project uses into that project's `.claude/skills`.
- [ ] Keep `CLAUDE.md` files in parent folders (such as `~/dev/CLAUDE.md`) short: every project below them reads them on every turn.
- [ ] Disable a project plugin in a project that does not use it.

## Plugins

- Install with project scope unless every project uses the plugin: `claude plugin install <name> --scope project` from the project folder.
- Audit with `claude plugin list`, and remove what went unused for a month.

## MCP servers

An MCP server adds all of its tool names to every session; a CLI costs nothing until it is called.

- Prefer a CLI when one exists: `gh` instead of the GitHub MCP, `cf` instead of a Cloudflare MCP, the `supabase` and `aws` CLIs the same way. For SonarQube Cloud, the `sonar` skill reads the web API instead of the SonarQube MCP server.
- Keep user-scope MCP servers at zero. Add a server only in the repo that needs it, from that repo's folder: `claude mcp add --scope project <name> ...`.
- Playwright MCP returns large page snapshots: keep it in the repos that test a UI.
- Turn a server off for one session with `/mcp`.

## claude.ai connectors

Connectors and plugins synced from the claude.ai account load in every session.

- A synced plugin turns off with `claude plugin disable <name>@synced --scope user`. That writes `"<name>@synced": false` into the live settings, so copy it into `enabledPlugins` in `claude/settings.json` before the next `update.sh`.
- A connector (Gmail, Drive, Notion, ...) turns off for Claude Code with `{"serverName": "claude.ai <Name>"}` under `deniedMcpServers`, and stays in claude.ai chats. Disconnecting it on claude.ai (Settings → Connectors) removes it there too.

## Skills

Each skill puts its `description` into every session.

- `skillOverrides` in the settings turns a skill off without touching its files: `"off"` hides it, `"user-invocable-only"` keeps `/name` but hides it from Claude, `"name-only"` drops the description. It covers your own and claude.ai skills, not plugin skills.
- Keep one trigger phrase per distinct case and cut the synonyms. A description too short to fire costs more than its tokens.
- Add `disable-model-invocation: true` only to skills you always type by name: their description stays out of context, and Claude never starts them on its own.
- List only the skills you use in `external-skills.yaml`, and delete the line of a skill that never fires. `/context-report` lists the skills, plugins and MCP servers no session used, and where to remove each.

## Instructions

- Keep `~/.claude/CLAUDE.md` and project `CLAUDE.md` files short. Every line is read on every turn.
- Put long reference material in a doc and point to it by path.
- Leave out of `CLAUDE.md` what the code or the README already says.

## Settings

- Opus at medium effort by default (`modelSettings`, which `/effort` writes). `update.sh` puts the default back, so a change made with `/model` or `/effort` lasts until the next run. Raise it with `/effort high` for hard debugging or design; switch to Sonnet with `/model` for quick questions.
- Subagents run on the session's model: code review and other judgment work hands off to them. Give a custom search agent `model: haiku` in its own definition for cheap sweeps.
- Keep `autoCompactEnabled` on.
- Reads of build output (`node_modules`, `dist`, `.next`, `coverage`), Terraform caches (`.terraform`, `.terragrunt-cache`) and lock files are denied, at any depth. The rules also block Bash commands that read those paths, so a check that must read them belongs inside a script. To read one on purpose, allow that path for the session.
- The status line runs the globally installed `ccstatusline` (`npm i -g ccstatusline`), not `npx -y ...@latest`, so a refresh makes no network lookup.

## Habits

- Start Claude Code in the project folder, not a parent folder or `~`. Only that project's `CLAUDE.md`, skills, settings, plugins and MCP servers load, Claude does not have to search for the project, and its searches cover fewer files.
- `/clear` between unrelated tasks, `/compact` with a focus note before the context is full.
- A subagent for broad searches and noisy output; only its summary returns.

## Measuring

`/context` (what fills it now), `/cost` and the status line (spend), `/insights` (recent sessions). `codeburn` and `agentsview` (Homebrew) break the logs in `~/.claude/projects/` down by task, model and project.

## Before adding a plugin, MCP server or skill

1. Is there a CLI that does it?
2. Which single project needs it? Install it there.
3. What does `/context` show before and after?
