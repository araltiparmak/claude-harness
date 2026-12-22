---
name: dev-log
description: Logs an important input for all developments (a decision, a requirement, an answer from a person, a constraint, a link) in ~/dev/docs/dev-log/general.md, and reads the log back. Use when the user says "log this", "remember this decision" or "what does the dev log say", or starts a message with "dev-log" and the input.
---

Arguments passed: $ARGUMENTS

The log is one file for all developments, in English: `~/dev/docs/dev-log/general.md`. If it does not exist, create it with the heading `# Dev log`.

**To read it back,** show the entries that match the question and change nothing.

**To add,** record the arguments as the input: fix spelling only, and add no context from the conversation. Without arguments, condense the latest important input in the conversation, or ask what to log if there is none. Append one entry for each item at the end of the file:

```markdown
## YYYY-MM-DD - <short title>

- **Input:** <the decision, requirement, answer, or constraint>
- **Source:** <person, ticket, document, or meeting>
- **Effect:** <what this changes in the work>
```

- The date comes from the system. A source or an effect that you do not know is `unknown`.
- Leave out ticket keys, branch names, secrets, tokens and personal data.
- If an identical entry exists, say so and add nothing.
- Older entries stay as they are. To correct one, add a new entry that names the old one.

Then tell the user the file path and the entry title in one sentence. Do not commit the file.
