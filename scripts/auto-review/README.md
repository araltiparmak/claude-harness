# auto-review

Reviews the pull requests that wait for you as a code owner, with your own `pr-review` skill on Sonnet, and posts the result from your GitHub account. `gh` finds the pull requests, so a run with nothing to review uses no tokens.

**It can approve.** An approval may be all that a pull request needs to merge, so do a dry run first.

## Use

```bash
scripts/auto-review/auto-review.py --dry-run             # print the reviews, post nothing
scripts/auto-review/auto-review.py --dry-run <pr-url>    # try it on any pull request, also a merged one
scripts/auto-review/auto-review.py                       # review and post now
scripts/auto-review/auto-review.py start                 # run on weekdays, every 15 minutes from 09:30 to 16:00
scripts/auto-review/auto-review.py status
scripts/auto-review/auto-review.py stop
```

It runs `/pr-review <pr-url>`, so that skill must be in `~/.claude/skills` on the computer; this repo does not include it, and without it the script stops. It also needs `git`, `claude` and `gh`, both signed in; `gh` needs the `read:org` scope to see team members. `start` is macOS only. Run `start` again after you change the times or move the repo. Each run writes to `~/Library/Logs/auto-review.log` and shows a notification for each pull request.

## Which pull requests

All of these must be true:

- open, not a draft, and created in the last 7 days
- your review, or that of a team you are in, is requested because of `CODEOWNERS`; a request that someone added by hand does not count
- you have not reviewed its last commit yet

So a pull request comes back only when it has a new commit and your review is requested again. A link that someone sends in chat is not enough.

## What it posts

| Claude's verdict | Review |
|---|---|
| Understood the change, nothing blocking | Approval, with any minor findings as comments |
| A blocking finding, or unsure | Comment, no approval |

It never requests changes. A comment review also takes the pull request off your review requests on GitHub, so the notification and the log are what tell you that it still needs you. Findings go on their lines, or in the review text when the line is not in the diff. The review text ends with the model that wrote it, such as "AI review by Claude Sonnet." If the pull request gets a new commit during the review, nothing is posted. A diff above 300,000 characters is left to you, with one notification. A review that fails is tried three times for the same commit, then also left to you; delete `~/.cache/auto-review/tries.json` to try again.

## Safety

The author of a pull request writes the text that Claude reads, and could try to talk it into an approval. Claude can therefore only read: a temporary checkout, the folder of your skill, and `gh pr view`, `diff` and `checks` of that one pull request. Your other files and pull requests stay closed, because what Claude reads could end up in the review. It gets no MCP servers, and no settings, skills or `CLAUDE.md` from the repo under review. The script does the posting. The `permissions.allow` rules of your own `~/.claude/settings.json` do apply, so keep a broad one such as `Read` or `Bash(gh:*)` out of it. Claude can still be wrong, so keep a second required reviewer on critical repos.

A step of the skill that needs another tool, such as Jira, is refused, and the review goes on without it. Add read-only commands to `ALLOWED` in `auto-review.py`. `gh api` is always refused: it can also write.

It does not look at CI results. Let branch protection require them.

## Change it

The review rules are those of your skill. The skill's name, the model, allowed commands, age limit, size limit and times are constants at the top of `auto-review.py`.
