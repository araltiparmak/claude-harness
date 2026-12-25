---
name: retro
description: Looks back at a Claude Code session, finds what went wrong or took too long, and names the cheapest check, rule or doc that would have caught it. Use only when typed as /retro, optionally with a session ID, a PR or what went wrong.
disable-model-invocation: true
---

# Retro

Arguments passed: $ARGUMENTS

The aim is a better environment for the next session, not a report on this one. `/worklog` measures what sessions cost; this skill asks why they went wrong.

## 1. Read the evidence

- **No arguments, or a description of what went wrong:** use this conversation. Do not read its transcript from disk.
- **A session ID:** the transcript is `~/.claude/projects/*/<id>.jsonl`. It can be very large, so never read it whole. With a short script, print only the user's prompts and the failed tool results, each cut to 300 characters. Read more only around a line that matters.
- **A PR:** read its review comments, its failed checks and the commits after the first review.

Look for these signals:

- The user corrected Claude, repeated an instruction or undid a change.
- Claude said that something worked, and it did not.
- A test, a build or a reviewer found a mistake late.
- The same command failed more than once, or Claude searched long for a file or a fact.
- A tool printed far more than was needed.

## 2. Find the cheapest catch

For each finding, read what the repo already has (its check scripts, CI, linter config, `CLAUDE.md`) and stop at the first line that fits:

1. **A check exists but did not run or is broken:** wire it up.
2. **A machine can see the mistake:** a type, a lint rule, a test, or a step in the repo's check script.
3. **The mistake must be stopped before it happens:** a permission rule or a hook.
4. **Claude could not know a fact:** one line in the repo's `CLAUDE.md` that states it or points to the file. Use the global `CLAUDE.md` only when it holds in every repo.
5. **A skill gave a wrong or missing step:** change that skill.

Every `CLAUDE.md` line costs tokens on every turn, so prefer 1 to 3. When a rule was there and Claude ignored it, do not write it again in stronger words: turn it into a check, or delete it.

Leave out a mistake that happened once, was cheap and is unlikely to come back. "Nothing to change" is a good result.

## 3. Report

At most five findings, the most costly first:

| What went wrong | Evidence | What would have caught it | Where |
|---|---|---|---|

The evidence is a quote, a command or a commit, not an impression. Mark a cause that you guess as a guess. Under the table, name the one change you would make first and why.

Then ask which changes to make, and change nothing before the answer. After a change to a check, show that it fails on the old mistake and passes now.
