# Cobra Kai deck: ideas

A deck (or artifact) for teammates on working fast with Claude Code: fast CI, fast review, finish tasks quickly, cut scope. Each dojo from Cobra Kai (and the original Karate Kid films) takes one job in the delivery loop. Candidate format: the `trailer` skill (movie theme, rolling credits).

## Cobra Kai: start

- **Strike first**: do not wait for perfect requirements. Start with a rough prompt, look at the first draft, correct. A draft is cheap and shows what you actually want. Matches the global rule "ship a working fallback at once and list what is left". Large or unclear tasks still get a plan first: start rough, plan the big ones.
- **"Fear does not exist in this dojo"**: merge without fear, because CI is fast and the guardrails catch mistakes.

## Eagle Fang: speed

- **The eagle's dive**: from above you see the whole board. Pick one target, dive, finish it. One task, one PR, done. (Our framing of the dojo name, not a quote.)
- **No ceremony** (Johnny's style): skip process nobody needs. Short PR description, fix review nits in the same pass.

## Miyagi-Do: discipline that keeps speed safe

- **Bonsai / addition by subtraction**: prune to the shape you want. Cut scope: every line cut is less to write, less CI, less review. Also applies to CLAUDE.md and skills: delete rules Claude already follows; context is limited. Main slide.
- **"First learn stand, then learn fly"**: ship the smallest working slice first; polish and extras go to a follow-up.
- **"Walk middle, sooner or later get squish, just like grape"**: an item is in scope or out. Half-done "maybe" items and long-lived branches get squished.
- **Wax on, wax off**: small PRs with the same shape every time, so review takes minutes. A prompt typed for the third time becomes a skill.
- **"Best defense: no be there"**: code you do not write needs no CI and no review. Can merge into the bonsai slide. Second use: deny rules in settings (for example `terraform apply`), so a dangerous command never runs.
- **Crane kick**: one clean finishing move. Get it merged, close the task.

## Close: Miyagi-Fang / Balance

The dojos join forces against Cobra Kai. Start like Cobra Kai, move like Eagle Fang, stay safe with Miyagi-Do discipline.

## Dropped

- **Strike hard / No mercy**: did not fit the tone; the focus is speed, not force.
- **Sweep the leg**: the anti-pattern of winning by cheating (deleting a test to make CI pass). Kept out of the speed story; could return as a warning slide.

## Notes before building

- Short quotes only. No stills, logos or music from the show; make our own visuals.
- Bonsai, crane kick, wax on, and most Miyagi lines come from the original Karate Kid films, not the series. Label them that way.
- Eagle Fang wording from the series is not verified: use ideas and images, not quotes.
- Find out which character says "addition by subtraction" before crediting it.
