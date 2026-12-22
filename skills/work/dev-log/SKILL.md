---
name: dev-log
description: Logs an important input for all developments (a decision, a requirement, an answer from a person, a constraint, a link) in a log file under ~/dev/docs/dev-log. Use when the user says "log this", "add to dev-log", "note this input", "remember this decision", or starts a message with "dev-log" and the input. Also use to read back the log.
---

Arguments passed: $ARGUMENTS

Store all entries under `~/dev/docs/dev-log/`. Write the entries in English.

## Step 1: Find the log file

Use one file for all entries: `~/dev/docs/dev-log/general.md`. The log is valid for all developments.

- Do not use a ticket key, a Jira key, or a branch name in the file name, the heading, or the entry.
- Do not create more files. Add every entry to this file.
- If the input holds more than one item, split it. Write one entry for each item.

List the folder first. Reuse the file when it exists.

## Step 2: Decide what to do

- **Add** (the default): the user gives an input to record.
- **Read**: the user asks what the log says. Show the matching entries from the file. Do not edit the file.

For an add:
- **Arguments given**: record them as the input. Fix spelling only. Do not add context from the conversation.
- **No arguments**: condense the latest important input in the conversation. If there is none, ask what to log.

## Step 3: Write the entry

If the file does not exist, create it with the heading `# Dev log`.

Append the entry at the end of the file. Use this format:

```markdown
## YYYY-MM-DD - <short title>

- **Input:** <the decision, requirement, answer, or constraint>
- **Source:** <person, ticket, document, or meeting>
- **Effect:** <what this changes in the work>
```

Rules:
- Get the date from the system. Do not guess it.
- Write one entry for one input. Different items get different entries in the same file.
- If the source or the effect is unknown, write `unknown`. Do not invent it.
- If an identical entry exists, say so and add nothing.
- Do not edit or delete older entries. To correct one, add a new entry that names the old one.
- Do not store secrets, tokens, or personal data.

## Step 4: Report

Tell the user the file path and the entry title in one sentence. Do not commit the file.
