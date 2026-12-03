---
name: movie-deck
description: Builds a movie-themed HTML slide deck as an Artifact - a trailer for a team result, hackathon, demo or launch - on a dark night field with soft glows, scan lines, a HUD corner frame, poster type, a gate-vs-guardrail picture and a rolling film-credits ending. Use when the user asks for a movie, film, trailer or cinematic theme for slides, or for the "hackathon deck" style.
---

# Movie deck

`template.html` (next to this file) is the deck. It holds the look, the navigation, and the credits roll. Copy it, pick a theme, and fill the slides. The look stays the same for every theme; only the 7 colours, the title picture, and the wording change.

## Steps

1. Copy `template.html` to `<work-folder>/index.html`. Put each screenshot next to it as a JPEG of 1600 px or less (`sips -Z 1600 in.png --setProperty format jpeg --out shot.jpg`).
2. Pick a theme from the table and set the 7 `:root` colours. The user can name a film genre or a colour mood; map it to the nearest row.
3. Replace every `{{...}}` placeholder. Delete the slide types the deck does not need, and copy the ones it needs more than once. Keep 10 slides or fewer, and keep the credits slide last.
4. Change the title SVG to a picture of the theme (a reticle, a searchlight, a planet, a compass), in `currentColor` so it follows the accent.
5. Set `{{DECK LABEL}}` to the deck title in capitals. It shows at the top left of every slide.
6. Check that no `{{` is left: `grep -c '{{' index.html` gives 0.
7. Publish with `publish_files` (`index.html` and the images). The task is done when the Artifact URL opens and the credits roll starts at once on the last slide.

## Themes

All themes are dark and soft (pastel accent on a near-black field). The scan lines, glows, and HUD frame do not change.

| Theme | Mood | --bg | --bg2 | --ink | --dim | --accent | --steel | --line |
|---|---|---|---|---|---|---|---|---|
| Machine HUD (sci-fi, robots) | sage green | #11161b | #182028 | #e2e7ec | #9aa8b6 | #8cc9a6 | #7d97b0 | #26313d |
| Night city (noir, detective) | soft amber | #13141a | #1b1d25 | #e6e4df | #a6a39b | #e3c48d | #7f8ea3 | #2a2c36 |
| Deep space | lavender | #121220 | #1a1a2c | #e5e3f0 | #a29fbd | #b8a8ec | #7f9cc4 | #2a2940 |
| Ocean heist | aqua | #0f171a | #152126 | #e0ecee | #93abb0 | #8fd6d2 | #8ba3c7 | #22343a |
| Western | dusty peach | #17130f | #211b16 | #ece3d8 | #ad9f8e | #e8b48f | #9aa6a0 | #352c24 |
| Fantasy quest | rose | #161219 | #201a24 | #ece2ea | #a998a6 | #e8a9bd | #9aa2cf | #33283a |

Evoke the genre with words and simple shapes only. Use no film title, character, logo, quote, or poster art.

## Slide types in the template

- **Title**: kicker, h1, tag line, a `MISSION / TIME LIMIT` readout, and the theme picture.
- **Numbers**: 3 big tiles. Every number comes from the user or a source, and `.note` names the source.
- **Screenshot**: one `.shot` image with caption chips.
- **Three cards**: reasons, roles, or lessons. For a series, write the kicker as "What helped · 1 of 4".
- **Checklist**: diamond bullets in 2 columns, with chips.
- **Gate vs guardrail**: the comparison of a blocking review (gate) and support at the sides of the road (guardrail). The `.on` card is the recommendation. When the slide is about another team, write the lead with respect for their expertise.
- **Credits**: cast, tagline, sequel line ("The team will be back. 😎"), a call-to-action button, and an `.after` line that fades in when the roll ends.

## Credits roll

When the last slide shows, the `.credits` block rolls up from the bottom edge and leaves at the top. Then it shows again in place, and the `.after` line fades in. A click on the slide skips the roll. Reduced motion turns it off.

- The JS sets `--from` and `--to` from the measured slide, so the first line shows at once. Keep that code when you edit the roll.
- To change the speed, change `34s` in both `.rolling` animation rules. More content needs more time: about 1 s for each 30 px of credits height.

## Writing

- One message per slide. Short lines with a dry, proud trailer voice.
- Use the user's names and roles as given. Add nicknames only when the user asks.
- The user often wants to choose: when a line is a matter of taste (a tagline, a joke, an emoji), give 3 to 5 options before the edit.
