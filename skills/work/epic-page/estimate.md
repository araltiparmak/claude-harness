# Estimate rules

The page gives one estimate for the whole epic: the token cost in dollars and the effort in focus days, for the work of the driver. Count investigation and implementation, and give one number. QA effort stays out. Tasks have no estimate of their own.

## On the page

- The estimate goes on the hero line as plain text: the cost window and the focus days with the used cost right after the cost window ("$150-200 estimated, used $X · 9 focus days"). Nothing else.
- The page has no Estimate section and no paragraph of assumptions. The epic notes hold the assumptions.

## Models and cost

- Opus (planning, review) and Sonnet (code), mixed. Take the prices from the `claude-api` skill, never from memory.
- One session stays under 250K tokens of context. Count $3 to $5 for one session.

## Numbers

- Give the cost window in steps of 50, such as "$100-150". The top is at most 1.5 times the bottom.
- Use round numbers. Do not write "about".

## Days

1. Count the focus days (no meetings, no support, no other tickets) for the driver working with Claude.
2. Halve the first count: the first count has been twice too high.
3. Round the result up to a whole day.

When the scope changes, change the hero line in the same pass.
