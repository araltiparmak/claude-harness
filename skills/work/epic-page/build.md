# Building or reworking an epic page

For a new page, a new task, a change of scope, a new diagram or a new section. The edit rules in [`SKILL.md`](SKILL.md) apply here too.

The PM reads the top of the page: the hero, the business value, the PM summary, the scope with Later, and the dependencies. Engineers open the tasks.

## Tasks

A **task** is one piece of work that an engineer can deliver alone, like a sub ticket. Its label is `Task 1`, and its anchor is `#task-1`. On a ticket page, the tasks are the parts of the ticket, and one task is fine.

- **One behaviour is one task**, even across two repos: "The order page refuses a blocked customer" holds the API refusal and the page that shows it. Never split a task by layer. Make two tasks only when two people can deliver them alone.
- **Infrastructure belongs to the task that needs it.** Code and its AWS resources deploy together, so they are one task with one assignee. Make a DevOps task only for work that no code task owns, such as a new AWS account.
- **The split by repo happens at PR level.** The assignee decides how many PRs a task gets. One PR can carry several tasks, and one task can have several PRs.
- **Types:** `FE`, `BE`, `DevOps` or `QA`, as one `.ty` pill after the status badge (`BE, FE` when both). Code with its infrastructure is `BE`. `DevOps` is only for work with no code. The type does not pick the assignee.
- **Every epic has one Tests task**, the last task, type `QA`. It writes the automated tests for the epic in the test repo that the epic notes name (put the repo and its pipeline page in References). Its acceptance criteria are the behaviours of the other tasks, with a link to each task. The PR of the test repo goes in its own row of Pull requests.

## Team

The epic notes list the people, their roles and the **driver**: the engineer who keeps the page and the plan current and removes blockers.

- Unless the user names someone else, the driver takes every task except the Tests task. That one belongs to the QA engineer in the epic notes, and to the driver while they are out. Never pick any other assignee by role.
- The PM works on every task, so the page names the PM only when they own an item: a decision or a design.

## Steps

1. **Start from the current page.** Work on the local copy in `page/` of the epic folder, because the check in step 6 reads a file. For a new page, copy `template.html` to `page/index.html` and `template.css` to `page/css/site.css`. For an existing page, run `get_artifact` and compare its version with the version in the epic notes. If they differ, a co-writer published: write the live page from `read_artifact` to `page/index.html` before you change it. A full read costs about 11,000 tokens, so skip it when the versions match.
2. **Collect the facts.** Read the epic and its tickets with the issue tracker tool that the epic notes name. Get the state of each PR with `gh pr view`. Check AWS with the read-only profile that the epic notes name. Read every link of the epic: mockups, UI proposals, Confluence pages, the implementation proposal, related tickets. Put each one in References, and link it from the task it belongs to. A proposal is a reference, not proof. When a source disagrees with the page, write the difference as an open question for the PM or as a task assumption.
3. **Draw the diagrams** with the `diagram` skill, hand-drawn (D2 with `SKETCH=1`, for flows too: Mermaid has no sketch look), as SVG files under `img/`, each shown in a `.fig`. Keep each picture near 1:1 or 2:1, and wrap long chains into stacked groups. Use at most 4 diagrams, plus the task dependency diagram.
4. **Fill the sections in this order.** Drop a section that has nothing to say:

   | Section | Content |
   |---|---|
   | Hero | `.tab` with the epic key and name, then one plain `.owner` line without badges, its parts split by a middle dot: the driver, the Jira key as a link to the Jira epic or ticket (never to the Artifact), the estimate ([`estimate.md`](estimate.md)). Then an `h1` that states the outcome (two lines at most) and a `.lead` (three lines at most). No done count, no time to prod, no KPI tiles |
   | Business value | `.val` with three cards (The problem, What we gain, If we do nothing), one or two sentences each, and one short `.note` on how we measure success. The facts come from the PM's source (a business case or the epic): do not invent numbers. If the source is old or the initiative is on hold, say so in the `.note` and add an open question for the PM |
   | The big picture | one `.fig` of the flow with a `.cap`, then **How it works**, the PM summary (below), as a `ul.in` |
   | Scope | two columns: `ul.in` In scope, `ul.out` Out of scope. An out-of-scope item links to its later epic or ticket when one exists. Then **Later** in the same section: next steps, one bold name each, not repeated in Out of scope |
   | Risks and decisions | a closed `details.fold` with the counts in its `summary` ("6 risks, 12 decisions"), then two columns in `.grid2` |
   | Dependencies | a closed `details.fold` "Open needs (N)" with one `.stack` table: Needs, From, For. One row for each open need from outside the team. Move a met need into a closed `details.fold` "Done (N)" below the table. Do the same for a closed risk ("Closed (N)") and a done Later item ("Done (N)"). Drop an empty box |
   | Tasks | the task dependency diagram in a closed `details.fold`, then one closed `details.spec` for each task, the Tests task last. A data integration can take time: the diagram starts it early |
   | Architecture | a `.note` "Green is new.", the `.fig` with `.new` items, each starting with the bold name of a new or changed part. Then other diagrams and tables that only engineers need, such as where requests enter and a sequence |
   | General questions | **Optional.** Questions that belong to no single task, with the same `.ans` box |
   | Pull requests | one `.prcard` for each repo, with each PR, its state and its tasks. Until the first PR exists: one line "No PR yet" |
   | Environments | a `.stack` table: one row for each stage and one column for each app in the epic notes. Link the **affected page** of each stage, not the base URL. Its path is the page's route in the code of the app's repo. If you did not open the page, write that you read the path from the code |
   | References | every external resource as `li` with an `id`, and the tasks it belongs to. The Jira epic is one of them |
   | Footer | always last: one `.note` line, "Team name · Driver Name · Updated D Mon YYYY", with the names from the epic notes. Set the date on each publish. No editor list |

   Bands alternate plain and `alt`, starting with a plain hero. When you drop a section, flip the bands after it.

5. **Write each task** in this order inside its `details.spec`:
   1. The `summary`: the ID, the name, the status badge, the `.ty` pill, then `.who` with the assignee, the repos and the PRs (`.pr` with the state, or "no PR yet"). No Jira key: the epic Jira link in the hero is the only one.
   2. A `.note` with the status `select.stsel`. No estimate in a task.
   3. `.ba` Before / After.
   4. "Acceptance criteria" as `ul.ac`. Every task has at least one.
   5. "APIs" as a `.stack` table (Method and path, Caller, Purpose), only in the task that builds or changes an API. Add a `.note` "The paths are a proposal. The PR fixes them." until the PR exists.
   6. "Scenarios" as a decision table, when the behaviour depends on more than one condition.
   7. `.asm` Assumptions, `.dep` Dependencies and blockers (only the open ones), `.oq` Open questions (only the unanswered ones).
6. **Check** the page: `python3 ~/.claude/skills/epic-page/scripts/check-page.py <page>/index.html`. It prints `OK`, or one line for each broken anchor, external link without a References entry, wrong status, task without acceptance criteria, or missing Tests task. Fix each line, then run it again.
7. **Publish** to the same artifact with `publish_files`, so the URL stays. Write the new version in the epic notes. Tell the user what changed and anything the live data contradicts.

The page is done when the check prints `OK` and every task has an assignee.

## The PM summary

- Call it "How it works" on every page. It replaces an epic Before / After: the business value card "If we do nothing" already tells the before.
- Write 5 to 8 plain sentences, one for each behaviour that the PM cares about: what the user sees, what we keep, what we do not keep, where a record lives, what still goes through.
- Use no technical words: no endpoints, tables, queues or class names. A reason code is fine.
- End each sentence with a link to the task, question or decision that owns it. An idea for later is one sentence with a link to its Later item.

## Build rules

- **Small page.** Keep the page small to medium, with no audience section and no audience labels (who checks what).
- **Epic colour.** Pick `--tab` at random from `#4f6f8f`, `#54785e`, `#8a5a7c`, `#3f7a7c`, and write it in the epic notes. Never brown or orange.
- **No proof boxes.** Tests, CI runs, Sonar results, AWS console links and commits stay out.
- **No technical deep dives.** No technology comparisons, limits or sizes: they belong in the PR. A decision is one sentence.
