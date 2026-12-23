# pr-review

Reviews the pull requests that wait for you as a code owner, with Claude on Sonnet, and posts the result from your GitHub account. `gh` finds the pull requests, so a run with nothing to review uses no tokens.

**It can approve.** An approval may be all that a pull request needs to merge, so do a dry run first.

## Use

```bash
scripts/pr-review/pr-review.py --dry-run             # print the reviews, post nothing
scripts/pr-review/pr-review.py --dry-run <pr-url>    # try it on any pull request, also a merged one
scripts/pr-review/pr-review.py                       # review and post now
scripts/pr-review/pr-review.py start                 # run on weekdays, every 15 minutes from 09:30 to 16:00
scripts/pr-review/pr-review.py status
scripts/pr-review/pr-review.py stop
```

It needs `git`, `claude` and `gh`, both signed in; `gh` needs the `read:org` scope to see team members. `start` is macOS only. Run `start` again after you change the times or move the repo. Each run writes to `~/Library/Logs/pr-review.log` and shows a notification for each pull request.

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

It never requests changes. Findings go on their lines, or in the review text when the line is not in the diff. The review text ends with the model that wrote it, such as "AI review by Claude Sonnet." If the pull request gets a new commit during the review, nothing is posted. A diff above 300,000 characters is left to you, with one notification. A review that fails is tried three times for the same commit, then also left to you; delete `~/.cache/pr-review/tries.json` to try again.

## Safety

The author of a pull request writes the text that Claude reads, and could try to talk it into an approval. Claude therefore gets only `Read`, `Grep` and `Glob` on a temporary checkout, with no shell, network, settings, skills or `CLAUDE.md`; the script does the posting. This limits what a hostile pull request can do, but Claude can still be wrong, so keep a second required reviewer on critical repos.

It does not look at CI results. Let branch protection require them.

## Change it

The model, age limit, size limit and times are constants at the top of `pr-review.py`. The review instructions are in `prompt.md`.
