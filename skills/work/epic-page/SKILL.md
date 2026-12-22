---
name: epic-page
description: The house style for epic and ticket Artifact pages — the big picture, diagrams, before and after, and the tasks (sub tickets) with assignee, acceptance criteria, proof, PRs, dependencies, blockers and open questions. Use when building or updating such a page, adding a task, a Proof box or a reference, or marking a task done.
---

# Epic page

One page holds everything about one epic, or sometimes one ticket: the outcome, the big picture, the tasks, the decisions, the PRs, the AWS resources and the app pages that show the change. A reader opens no other page to know the state of the work. [`template.html`](template.html) is the single source of truth for the CSS and every component. Copy its markup and classes as they are.

Call the artifacts `guide` tool (topic `pages`) before the first publish of a session: it owns the page contract. This skill owns the look and the sections.

## Tasks

A **task** is one piece of work that an engineer can deliver alone, like a sub ticket. Its label is `Task 1`, `Task 2`, and its anchor is `#task-1`, `#task-2`.

- A task usually belongs to one repo. One repo can have several tasks. A task without a repo is fine for AWS, config or data work.
- The assignee of a task decides how many PRs it gets. One PR can carry several tasks, and one task can have several PRs. The Pull requests section shows this map.
- For a ticket page, the tasks are the parts of the ticket. One task is fine.

## Steps

1. **Start from the live page.** For an existing Artifact, read its URL first and build on that version. Co-writers publish to it, so their changes stay. For a new page, copy `template.html` into the epic's notes folder (see [Epic notes](#epic-notes)).
2. **Collect the facts.** Read the notes folder first. Then read the epic and its tickets in the issue tracker. Get the state of each PR with `gh pr view`. Check AWS with a read-only profile.
3. **Draw the diagrams** with the `diagram` skill as PNG files under `img/`: the big picture, and a before and after when the flow changes. Use the Architecture section only when parts are new or changed.
4. **Fill the sections in this order.** Drop a section that has nothing to say:

   | Section | Band | Content |
   |---|---|---|
   | Hero | plain | `.tab` with the epic key and name (big, red, the first thing on the page), an `h1` that states the outcome, a `.lead`, four `.kpis` tiles |
   | Business value | `alt` | `.val` with three cards: The problem, What we gain, If we do nothing. Add one `.note` on how we measure success and on the status of the initiative |
   | The big picture | plain | one `.fig` (the before and after of the flow) with a `.cap`, then the epic `.ba` (Before / After) |
   | Architecture | `alt` | one `.fig`, then `.new` items, each starting with the bold name of a new or changed part |
   | Scope | plain | two columns: `ul.in` In scope, `ul.out` Out of scope |
   | Dependencies | `alt` | one `.stack` table: Needs, From, For. One row for each need from outside the team: UX, Data, another team, a decision. Drop it when there is none |
   | Who does what | plain | **Optional.** `.team` cards, then a `.stack` table: Task, Repo, Assignee, Status, PR. Add it only when the user names several people. PM and QA are always on the team, so they alone do not count |
   | Tasks | plain | a `.toc`, then one open `details.spec` for each task |
   | Risks and Decisions | `alt` | two columns in `.grid2` |
   | Later | plain | next steps, one bold name each |
   | Pull requests | `alt` | one `.prcard` for each repo: each PR with its state and the tasks it carries |
   | Environments | plain | a `.stack` table: Stage, one column for each app that shows the change, AWS. One row for each stage that has the change. Ask the user for the URLs |
   | References | `alt` | always last: every external resource as `li` with an `id`, and the tasks it belongs to |

   Bands alternate plain and `alt`. **Use at most 4 diagrams on a page.** The hero `h1` fits on two lines and the `.lead` on three lines at desktop width. Draw diagrams hand-drawn: D2 with `SKETCH=1` (Mermaid has no sketch look, so use D2 for flows too). Keep each picture near 1:1 or 2:1 and wrap long chains into stacked groups. If a section is dropped, flip the bands after it.

   Take the business value from the PM's source (a business case or the epic). Do not invent numbers. If the source is old or the initiative is on hold, say so in the `.note` and add an open question for the PM.
5. **Write each task** in this order inside its `details.spec`:
   1. The `summary`: the ID, the name, the status badge, then `.who` with the assignee, the part (BE, FE, DevOps), the repo and the ticket key.
   2. `.ba` Before / After.
   3. "Acceptance criteria" as `ul.ac`. Every task has at least one.
   4. "Scenarios" as a decision table, when the behaviour depends on more than one condition.
   5. `.asm` Assumptions.
   6. `.dep` Dependencies and blockers.
   7. `.oq` Open questions.
   8. `.proof` Proof, always last.
6. **Publish** to the same artifact, so the URL stays. Put the diagrams in with `publish_files`. Then tell the user what changed and anything the live data contradicts.

The page is done when every task has an assignee, acceptance criteria and a Proof box, the counts in the hero match the tasks, and every external link has its entry in References.

## Epic notes

- **Each epic has a notes folder**, named by its key, inside the epics folder in `~/dev`, since it holds work details. The `~/dev/CLAUDE.md` map gives the epics folder's path; when the map has none, ask the user for it and add it to the map.
- The notes folder holds the epic facts, the task list with assignees, the decisions, the open questions, the traps, the live Artifact link and the page source. Create it with the first page. Update it in the same pass as the page.

## Rules

- **Small page.** Keep the page small to medium. Do not add an audience section or audience labels (who checks what).

- **Driver near the title.** The hero shows `.owner` (the Driver badge and the name) right after the `.tab`.
- **Few states.** Tasks use only the five status badges. Other tables (Dependencies) have no status column. Do not invent states such as Open, To confirm or To agree.
- **Answers.** Each open question in the Open questions list ends with an `.ans` box, so viewers and commenters can answer there. Move the answered question to Decisions with the same ID.

- **No technical deep dives.** The page is for PM, QA and engineers. Do not add comparisons of technologies, such as a table of DynamoDB against SSM, limits, TPS or sizes. Put the decision in Decisions in one sentence. A deep dive belongs in a separate doc or the PR.

- **Prose** follows ASD-STE100: short sentences, active voice, one word for one meaning.
- **Status badge**: one of `To do`, `In progress`, `In review`, `Blocked`, `Done` (classes in the template). Put the same badge in all three places: the Who-does-what row, the toc entry and the task `summary`. A task is _In review_ when its PR is open, and _Done_ when its PR is merged.
- **Proof box** shows the change in a running system, so a reader can open it and see it work. Use these rows and drop the empty ones:
  - **PR:** each PR with its state from `gh pr view` (draft, open, merged).
  - **AWS <stage>:** console links to the Lambda, its logs, the tables, the queues, the SSM parameters and the cron rules, in the region of the stage.
  - **UI:** the page in the app that shows the change, and the UI design.
  - **Test:** the QA result or the manual test cases, with who ran them.
  - A `.note` that starts "Checked on D Mon YYYY:" and gives what you saw in the live system, for example "the cron rule is disabled".

  CI runs, Sonar results, commits and code lines stay out of Proof. The PR already carries them.
- **Dependencies and blockers** name the thing and its owner: another task (`<a href="#task-2">Task 2</a>`), another team, or an external release. Mark a blocker with `<b class="blk">Blocker</b>` and set the task status to `Blocked`.
- **Open questions** have IDs `Q-1`, `Q-2` over the whole page, anchors `#q1`, and name who answers. When someone answers, move the question to Decisions with the same ID.
- **Decisions** read "Decided on D Mon YYYY by Name: the answer."
- **Cross-links**: link to a task, a question, a decision or a reference with its anchor, for example `<a href="#q7">Q-7</a>` or `<a href="#r3">[R3]</a>`. Every `href="#…"` points to an `id` on the page.
- **Out of scope** names what the epic does not do, and links to the later epic or ticket when one exists.
- **Dates** are absolute ("2 Dec 2026").
- **Identifiers** (`code`) are fine here: this page is a working plan for the team.
