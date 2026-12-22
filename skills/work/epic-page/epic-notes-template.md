# Epic notes template

The epic notes (`epic.md`) are the memory of one epic between sessions. The page shows the plan, and Jira, the code and the decision log of the epic (if it has one) hold the truth. The notes hold only what a session cannot find fast in those places: where the truth lives, the reasons behind choices, code facts that took digging, and traps.

## Rules

- **Link, do not copy.** Name a decision by its ID and source (for example `D-3 on the page` or `D-3 in the decision log`) with one line of content. The source stays the truth.
- **Replace, do not append.** When a decision or a fact changes, rewrite its line. Delete lines that no longer apply. Keep no "changed on" trail: the page Decisions and the git history keep that.
- **Read the whole source before you write "no source".** Search every file in the source list for the term before you call a requirement invented or an assumption.
- **Keep it under about 900 words.** Move long detail, such as a full entry-point map, to a `reference.md` beside `epic.md`, with a one-line pointer.
- **Leave out what the page, Jira or the decision log hold:** task text, criteria, the API table, the decisions, the design. Keep no task list. The "Before you code a task" section sends a coding session to the page for the rest.
- **Date each code fact** with the day you checked it. A fact older than the last big change in the repo gets checked again before use.
- **Close it with the epic.** When the epic is done, delete the notes, or cut them to the traps and the code facts that other work can reuse.

## Shape

Copy this into `epic.md` in the epic folder: `$EPICS_DIR/<epic>/`, default `~/dev/docs/epics/<epic>/`. Never put it in this public repo. Drop a section that has nothing to say.

```markdown
# <Name> (<epic key>)

<Driver> is the driver. <One sentence: the outcome.>

Terms: <the 3 to 6 terms people use for this epic: service names, reason codes, key words>.

## The page

- Artifact: <URL> (slug `<slug>`), version `<version>`, read mode `<owner|users|org|public>`, epic colour `<hex>`. Write the new version after each publish.
- Source: `page/index.html`, `page/css/site.css`, `page/img/`, `page/img/src/*.d2`.
- Update flow: <the steps, only where they differ from epic-page>.

## Team

| Name | Role |
|---|---|
| <name> | <PM, BE engineer, FE engineer, DevOps engineer or QA> |

- Driver: <name>. The driver takes every task unless the user names someone else.
- Tests task: <name of the QA engineer>. While they are out, the driver does it.
- Footer: "<team name> · Driver <name> · Updated D Mon YYYY".

## Tools and places

- Issue tracker: <how to read the epic and its tickets, such as a Jira skill>.
- AWS: <the read-only profile>.
- Test repo: <URL>, and its pipeline page.

| Stage | <app> | <app> |
|---|---|---|
| dev | <base URL> | <base URL> |
| test | <base URL> | <base URL> |
| prod | <base URL> | <base URL> |

- Affected page: <where the route of each app is in the code, with one example path>.

## Before you code a task

1. Read the task on the live page: its acceptance criteria, scenarios, assumptions and open questions. These notes do not hold them.
2. If an open question blocks the task, stop and ask the user. Do not guess the answer.
3. Read the code again before you use a code fact from these notes.
4. Put the acceptance criteria of the task in the PR description, so the reviewer checks the same list.

## Sources

| Source | Where | Read on |
|---|---|---|
| Jira epic | <URL> | <date> |
| Decision log, if the epic has one | <repo, branch, path> | <date> |
| UI proposals | <links> | <date> |
| Not read | <what, and why> | |

## Ignored on purpose

- <A question or gap that the user skipped, with the date. The page must not ask it again.>

## Code facts (checked <date>)

- <A fact that took digging, with the repo and the class or file.>

## Traps

- <What went wrong once, or almost did, and what to do instead.>
```
