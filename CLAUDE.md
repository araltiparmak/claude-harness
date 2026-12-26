# CLAUDE.md

This repo holds a Claude Code setup: general-purpose skills (`skills/<group>/<name>/`), settings and global instructions (`claude/`), and `scripts/update/update.sh`, which installs all of it into `~/.claude`. The repo is public. Anything tied to private projects, accounts or data goes in a separate private repo with its own install script. A skill can also have its own public repo, like `diagram`, `trailer` and `worklog`: `update.sh` clones it beside this repo and links it from there, so edit it in that clone. `update.sh` touches only the skills of these repos and this repo's settings.

## Language

Everything in this repo is English: skills (every file inside them), docs, scripts, comments and commit messages. `scripts/check/check.sh` fails on any letter outside ASCII.

## Skill layout

```
skills/<group>/<name>/
  SKILL.md       required
  <anything>     reference docs, scripts, profiles the skill names by path
```

Related skills share a group folder, such as `show/` or `dev/`. A folder with a `SKILL.md` is a skill, at any depth; a folder without one is a group. Skill names stay unique across groups, because `update.sh` links each skill into `~/.claude/skills/<name>` by name. A skill that needs a file from outside its folder resolves its own path with `cd -P` and `pwd -P`, since that path is a symlink. A skill with no relatives, like `todo`, sits directly in `skills/`. `archive/` holds skills that are kept but not installed.

`SKILL.md` frontmatter needs `name` (matches the folder, kebab-case) and `description`. Write the description as the trigger: what the skill does, then the phrases or situations that should fire it, one phrase per distinct case. Keep it valid YAML: no colon followed by a space, and no ` #`. Add `disable-model-invocation: true` for a skill that should run only when typed by name. Leave `allowed-tools` out: the setup runs in auto mode, where it would only skip the classifier. Leave `model` unset so the skill runs on the session's model, unless the skill does only mechanical work, like `epic` (`model: sonnet`).

## Used with other repos

Every change here has to work with these repos. Read the ones it touches before you finish.

- `terminal-aliases` calls `scripts/update/update.sh`, `scripts/auto-review/auto-review.py` and `skills/dev/react-app/cra.sh` by path. When you move or remove one, change its alias in the same go: `check.sh` reports a broken path when that repo is cloned beside this one. Claude's shell loads the aliases, so a deny rule for a command also needs one for each alias of it (`ta`, `tga`, `tg`).
- `dotfiles` links `~/.zshrc` from its repo, so that file is the same on every machine. What differs between machines, such as `SKIP_SKILLS`, goes in `~/.zshrc.local`.
- `private-skills` calls `scripts/update/build-settings.py` with three arguments and puts its own entries in the same `~/.claude/settings.json`. Keep both working, and keep skill names different from the ones there.
- `epic` prices sessions with `ledger.py` of the `worklog` repo, which it finds at `~/.claude/skills/worklog`. CI clones that repo for the test.

## Settings

Change settings in `claude/settings.json`, then run `scripts/update/update.sh`. It puts this repo's entries into `~/.claude/settings.json` and leaves every other entry there alone, so another repo can install its own with the same `build-settings.py`. When one of this repo's entries was changed in the live file, the script names it and writes nothing: move the change into the repo, then re-run. `model`, `effortLevel` and `modelSettings` never stop it; the repo's values come back on each run. Write paths as `$HOME/...`, never `/Users/...`.

What only some machines need goes in `claude/profiles/<name>.json`, which `update.sh` puts on top when that is the profile of the machine. `update.sh` asks for the profile once and saves it in `~/.claude/.harness/profile`. Skills that a profile leaves out go in `claude/profiles/<name>.skip-skills`.

Global instructions live in `claude/CLAUDE.md`; `~/.claude/CLAUDE.md` is a link to it, so an edit to either one changes the repo file.

## Before finishing a change

1. Keep the skill table in `README.md` listing exactly the skills in `skills/`, plus the skills with their own repo, linked to GitHub.
2. Run `scripts/check/check.sh`; CI runs the same script.
3. Run `scripts/update/update.sh` so `~/.claude` matches.

Plugins are listed in the README. Before adding a plugin, MCP server or skill, read `TOKEN-EFFICIENCY.md`: whatever loads at session start costs tokens on every turn.
