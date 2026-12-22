---
name: epic-page
description: The house style for epic and ticket Artifact pages - the big picture, diagrams, a plain summary for the PM, and the tasks (sub tickets) with assignee, acceptance criteria, PRs, dependencies, blockers and open questions. Use when creating a new epic or its page, building or updating such a page, adding a task or a reference, answering an open question, or marking a task done.
---

# Epic page

One page holds everything about one epic, or sometimes one ticket. A reader opens no other page to know the state of the work.

Call the artifacts `guide` tool (topic `pages`) before the first publish of a session: it owns the page contract. This skill owns the look and the sections.

**The epic notes** are `epic.md` in the epic folder, `$EPICS_DIR/<epic>/` (default `~/dev/docs/epics/<epic>/`), outside this public repo. They hold the team, the tools, the environments, the decisions and the traps, because this skill names no person, team, company URL or ticket. Read them before you touch the page, and update them in the same pass. If they do not exist, create them from [`epic-notes-template.md`](epic-notes-template.md).

**When you edit this skill:** this file stays under 1,100 words and [`build.md`](build.md) under 2,000 (`wc -w`). Before you add a rule, merge or cut one.

## Pick the path

- **Small edit** (a status, an answer to a question, a decision, a PR, a reference, a blocker, one line of a task): follow Small edits below, without `build.md` or the templates.
- **Build** (a new page, a new task, a change of scope, a new diagram or section): follow [`build.md`](build.md). [`template.html`](template.html) and [`template.css`](template.css) are the single source of truth for the CSS, the scripts and every component.
- **New epic:**
  1. Get the epic name in kebab case, the Jira key and the driver. Ask the user for what you do not know.
  2. Make the epic folder, and `epic.md` in it from the template.
  3. Build the page. Write its slug and version in `epic.md`.
  4. Tell the user to run `/epic-coordinator <epic> new`, which adds the PR checks and the price on the page.

## Small edits

**A task status:** `db_get` `status/task-N`, then `db_write` `{"s": "todo"}`, `"wip"` or `"done"` with its `ifVersion`. The page repaints the badge, so change no HTML and publish nothing.

**Any other edit:**
1. Read only the part you need, with `offset` and `limit` of `read_artifact`. Change it with `edit_version`, and set the footer date in the same call. Each new `href="#..."` points to an `id` on the page.
2. Make the same change in the local copy, `page/index.html` in the epic folder. The next build then needs no full read.
3. Write the new version in the epic notes, and any fact of the notes that the edit changed.

## Edit rules

These rules apply to every edit and every build.

- **No duplicates.** Say a fact once, in the place that owns it. Everywhere else, link to its anchor: a task, a question, a decision or a reference, such as `<a href="#q7">Q-7</a>` or `<a href="#r3">[R3]</a>`.
- **No invented requirements.** Every requirement traces to a source: the PM, the Jira epic, a linked page or the user. Search the whole source before you call one invented.
- **No technical detail in tasks.** A task says what changes and how to check it. Leave out versions, module names, runtimes, table schemas, status codes and class names. A short identifier that names the thing (a reason code, a repo) is fine, and so is the APIs table.
- **Show, do not explain.** Use an example, a scenario table or a before and after, not a paragraph. An assumption is one sentence plus one example ("End date 12 Dec: the block stops on 12 Dec, and the channel sends again on 12 Dec"). A rule that depends on conditions is a scenario table.
- **Statuses:** only `To do`, `In progress`, `Done` (classes `st-todo`, `st-wip`, `st-done`), only on tasks, and no done count. The template script gives each editor a status menu in every task and stores the choice with the `db` capability (`status/task-N`, field `s`). A saved status wins over the HTML, also after a republish. Before the first publish, call `declare_capabilities` with `{"db":{"rules":[{"path":"status","read":"view","write":"admin"},{"path":"usage","read":"view","write":"admin"}]},"user":{}}`.
- **Questions** have IDs `Q-1`, `Q-2` over the whole page, anchors `#q1`, and an `.ans` box. The full question stands in the `.oq` of the task it blocks, or in General questions when it belongs to no task.
- **On each update, read the answers:** the `.ans` boxes, the page comments and what the user told you. For each one, add its decision to Decisions with the same ID, delete the question (and the `.oq` box when it is empty), and fix the task text that it changes. Delete a blocker that is gone from `.dep` in the same way.
- **A question names a different person as answerer:** the PM, another team, UX. What the assignee can answer is work: write it as an acceptance criterion or an assumption. Ask for no approval: work on a task means it is a go.
- **Decisions** are one line each: "Decided on D Mon YYYY by Name: the answer." The source holds the reasons and the history. Merge open proposals by one person into one line.
- **Dependencies and blockers** name the thing and its owner: another task (`<a href="#task-2">Task 2</a>`), another team, or an external release. Mark a blocker with `<b class="blk">Blocker</b>`. It does not change the status. UX is never a blocker: say "may be needed, does not block".
- **Prose** follows ASD-STE100. **Dates** are absolute ("2 Dec 2026").
