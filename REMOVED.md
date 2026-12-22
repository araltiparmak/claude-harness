# Removed

Things taken out of this repo that may come back. Each one is still in git at the commit its command names; the command brings the files back. Some of these commits are on no branch, only in a pull request, so their commands fetch that first. After a restore, do the steps listed with it, then run `scripts/check/check.sh` and `scripts/update/update.sh`.

## visual-check skill

Took screenshots of web pages at phone and desktop width, in light and dark mode, with the local Chrome over the DevTools protocol, and listed content wider than the screen and console errors. Removed because it did not earn its place.

```bash
git fetch origin pull/3/head
git checkout cb72212 -- skills/visuals/visual-check
```

- Add its row to the Visuals table in `README.md`.
- Optional: the rule in `claude/CLAUDE.md` that made it run after every UI change (see `git show cb72212 -- claude/CLAUDE.md`).

## verify skill and its Stop hook

`stop-hook.py` ran a project's `.claude/verify` script when Claude was about to finish and the code had changed, and sent a failure back so Claude kept working. `/verify` wrote that script for a project. This repo's own `.claude/verify` ran `scripts/check.sh`. Removed because the global rule "run the typecheck and tests after a change" already covers it.

```bash
git fetch origin pull/3/head
git checkout cb72212 -- skills/dev/verify .claude/verify
```

- Add its row to the Dev table in `README.md`.
- Add a `Stop` hook to `claude/settings.json`: `python3 $HOME/.claude/skills/verify/stop-hook.py`.

## explain skill

Built a one-page brief that explained a feature to developers, testers and a PM: scope, architecture, flow and state diagrams, a decision table, rules with examples and open questions, as one HTML file. Removed because the epic page covers the same ground and is the one in use.

```bash
git checkout 632c9fb -- skills/visuals/explain
```

- Move it into a group folder (`skills/work/` holds the diagram skill now) and point the `render=` line of its `scripts/build.sh` at `skills/work/diagram/scripts/render.sh`.
- Add its row to the README skill table.

## diagrams: page.sh

Wrapped rendered diagrams (SVG or PNG) into one self-contained HTML page with light and dark theme, each diagram inlined as a data URI. Removed because PNG and SVG are the normal delivery, and the `explain` skill already builds pages with diagrams.

```bash
git fetch origin pull/3/head
git checkout cb72212 -- skills/visuals/diagrams/scripts/page.sh
```

- Add the "Web page or Artifact" bullet back under Delivery in `skills/visuals/diagrams/SKILL.md` (see `git show cb72212:skills/visuals/diagrams/SKILL.md`).

## eliminate skill

Listed every plugin, MCP server and skill that loads into each session with its tokens and recent use, asked section by section which to remove, and removed the chosen ones. Removed because `/worklog context` gives the same list and says where to turn each item off, without changing files.

```bash
git fetch origin pull/15/head
git checkout 61013e7 -- skills/eliminate
```

- Add its row to the README skill table.
- `eliminate.py` reads `Item.project` from worklog's `inventory.py`, as `context.py` does.

## worklog: price of unused items, minor measures, flow diagram

The report's Misc box priced every skill, plugin and MCP server that loaded unused, and a fold listed less important measures (cost per merged pull request, cost per ticket, output tokens per prompt). Removed because `/worklog context` lists the same unused items, and the fold changed no decision. The tip on sessions past 100k context went too, because it fired every month. `flow.mmd` and `flow.png` were linked from nowhere.

```bash
git show 4de2a45:skills/worklog/usage.py   # unused_of and loaded_cost
git show 4de2a45:skills/worklog/page.py    # Page.misc and Page.measures
git checkout 4de2a45 -- skills/worklog/flow.mmd skills/worklog/flow.png
```

- Copy the parts you want back by hand; `usage_of` took the rows of `context.rows` as a second argument.

## epic-page: pull requests section, done boxes, phone tables

The page had a Pull requests section with one card per repo, closed boxes for met needs, closed risks and done Later items, and tables that turned into cards on a phone. Removed because each task already shows its PRs, the boxes held only history, and the phone tables needed a copy of the column name in every cell.

```bash
git show 18a632c:skills/work/epic-page/template.html
git show 18a632c:skills/work/epic-page/template.css   # .prs, .prcard and .stack
git show 18a632c:skills/work/epic-page/build.md       # the rows of the section table
```

- Copy the parts you want back by hand.

## diagram: interactive HTML pages

The diagram skill could write an interactive page (hover, click, filter) and turn any HTML file into a PNG. Removed because the skill makes pictures, and another skill builds the page around them.

```bash
git fetch origin pull/19/head
git checkout c6e2226 -- skills/work/diagram/html.md
git show c6e2226:skills/work/diagram/scripts/render.sh   # the html) case
```

- Copy the `html)` case into `render.sh` by hand, and add the row for `.html` to the table in `SKILL.md`.
