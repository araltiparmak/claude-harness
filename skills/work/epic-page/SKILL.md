---
name: epic-page
description: The house style for epic and ticket Artifact pages - the big picture, diagrams, a plain summary for the PM, and the tasks (sub tickets) with assignee, acceptance criteria, PRs, dependencies, blockers and open questions. Use when creating a new epic or its page, building or updating such a page, adding a task or a reference, answering an open question, or marking a task done.
---

# Epic page

One page holds everything about one epic, or sometimes one ticket. A reader opens no other page to know the state of the work.

Call the artifacts `guide` tool (topic `pages`) before the first publish of a session: it owns the page contract. This skill owns the look and the sections.

**Size limit:** this file stays under 1,100 words, and [`build.md`](build.md) under 2,000 (`wc -w`). Before you add a rule, merge or cut one.

## The epic notes

**Each epic has a notes file**, `epic.md` in its epic folder (`$EPICS_DIR/<epic>/`, default `~/dev/docs/epics/<epic>/`), outside this public repo. It holds the team, the tools, the environments, the decisions and the traps. This skill names no person, team, company URL or ticket. Read the notes before you build or update the page. If they do not exist, create them from [`epic-notes-template.md`](epic-notes-template.md). Update them in the same pass as the page.

## Pick the path

- **Small edit:** a status, an answer to a question, a decision, a PR, a reference, a blocker, or one line of a task. Follow Small edits below. Do not read `build.md` or the templates.
- **Build:** a new epic, a new page, a new task, a change of scope, a new diagram or section. Read [`build.md`](build.md) and follow it. [`template.html`](template.html) and [`template.css`](template.css) are the single source of truth for the CSS, the scripts and every component.

## A new epic

1. Get the epic name in kebab case, the Jira key and the driver. Ask the user for what you do not know.
2. Make the folder `$EPICS_DIR/<epic>/`, and `epic.md` in it from the template.
3. Build the page with [`build.md`](build.md). Write the slug and the version in `epic.md`.
4. Tell the user to run `/epic-coordinator <epic> new`. It adds the PR checks and the price on the page.

## Small edits

1. **A task status:** run `db_get` on `status/task-N`, then `db_write` with `{"s": "todo"}`, `"wip"` or `"done"` and its `ifVersion`. The page repaints the badge. Do not change the HTML and do not publish.
2. **Any other edit:** read only the part you need with `offset` and `limit` of `read_artifact`, and change it with `edit_version`. Each new `href="#..."` must point to an `id` that exists on the page.
3. Make the same change in the local copy `page/index.html` of the epic folder, and write the new version in the epic notes. The next build then needs no full read.
4. Set the footer date in the same `edit_version` call.
5. If the edit changes a fact in the epic notes, change the notes too.

## Edit rules

These rules apply to every edit and every build.

- **No duplicates.** Say a fact once, in the place that owns it, and link to it from other places.
- **Cross-links**: link to a task, a question, a decision or a reference with its anchor, for example `<a href="#q7">Q-7</a>` or `<a href="#r3">[R3]</a>`.
- **No invented requirements.** Every requirement traces to a source: the PM, the Jira epic, a linked page or the user. Search the whole source before you call a requirement invented.
- **No technical detail in tasks.** A task says what changes and how to check it. Leave out versions, module names, runtimes, table schemas, status codes and class names. A short identifier that names the thing (a reason code, a repo) is fine. The APIs table is the one exception.
- **Show, do not explain.** Use an example, a scenario table or a before and after, not a paragraph. An assumption is one sentence plus one example ("End date 12 Dec: the block stops on 12 Dec, and the channel sends again on 12 Dec"). A rule that depends on conditions is a scenario table.
- **Statuses:** only `To do`, `In progress`, `Done` (classes `st-todo`, `st-wip`, `st-done`). Do not invent other states, such as Open, To confirm or To agree. Other tables have no status column. Any editor sets the status with `select.stsel`. The template script stores it with the `db` capability (`status/task-N`, field `s`) and repaints the badges. The page shows no done count. Before the first publish, call `declare_capabilities` with `{"db":{"rules":[{"path":"status","read":"view","write":"admin"},{"path":"usage","read":"view","write":"admin"}]},"user":{}}`. A republish does not reset a status.
- **Questions** have IDs `Q-1`, `Q-2` over the whole page, anchors `#q1`, and an `.ans` box. Write the full question inside the `.oq` of the task it blocks. A question that belongs to no task goes in General questions. **On each update, read the answers** (the `.ans` boxes, the page comments and what the user told you). For each answered question: add its decision to Decisions with the same ID, delete the question from its task `.oq`, and drop the `.oq` box when it is empty. Fix a task text that the answer changes. Do the same for a blocker that is gone: delete it from `.dep`.
- **A question names a different person as answerer**: the PM, another team, UX. If the assignee answers it, it is work: write it as an acceptance criterion or an assumption.
- **No approval questions.** Work on a task means it is a go.
- **Decisions** are one line each: "Decided on D Mon YYYY by Name: the answer." Leave out the reasons and the history: the source holds them. Merge open proposals by one person into one line.
- **Dependencies and blockers** name the thing and its owner: another task (`<a href="#task-2">Task 2</a>`), another team, or an external release. Mark a blocker with `<b class="blk">Blocker</b>`. A blocker does not change the status.
- **UX is never a blocker.** Say "may be needed, does not block".
- **Prose** follows ASD-STE100. **Dates** are absolute ("2 Dec 2026").
