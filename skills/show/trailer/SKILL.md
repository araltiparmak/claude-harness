---
name: trailer
description: Builds a movie-themed HTML slide deck as an Artifact - a trailer for a team result, hackathon, demo or launch - in one of five film themes (machine, noir, western, dojo, chisel) with a live animated scene behind every slide, a camera that moves between shots, and rolling film credits. Use when the user asks for a movie, film, trailer or cinematic theme for slides, for one of these themes, or for the "hackathon deck" style.
---

# Trailer

The `deck/` folder (next to this file) is the deck. `index.html` holds the slides and is the only file to fill. `film.css` styles the five themes, `film.js` runs the slides, the camera and the credits, and `scenes.js` draws the scene of each film with WebGL.

## Themes

Set `data-film` on the `<html>` tag. The scene, typeface, colours, card style and the way words arrive all follow from it.

| `data-film` | Scene | Cards become | Fits |
|---|---|---|---|
| `machine` | A camera eye with moving aperture blades, sage green on near-black | Bracketed readouts | AI, automation, infrastructure |
| `noir` | A figure with a red umbrella in the rain, then an office wall with blind shadows | Notes pinned with red string | Incidents, bug hunts, security |
| `western` | A railway running to the sun; the deck goes from sunset to starry night | Nailed bills | Legacy clean-ups, showdowns, small teams |
| `dojo` | The light one: ink mountains, a red sun, a brush circle | Hanging scrolls | Discipline, craft, training, doing less |
| `chisel` | One raw stone that is cut, roughed out and finished as the slides go on, with a glowing core | Slabs with cut corners | Cutting scope, starting fast, improving in rounds. Set `data-mood` on a slide to pick the stone: 0 raw, 1 first cut, 2 rough form, 3 finished |

When the user names a film or a mood, take the nearest theme. When they name nothing, pick by the "Fits" column and say which one you took. Evoke a genre with words and simple shapes only: no film title, character, logo, quote or poster art.

## Steps

1. Copy the `deck/` folder to a work folder and set `data-film` in its `index.html`. Put each screenshot next to it as a JPEG of 1600 px or less (`sips -Z 1600 in.png --setProperty format jpeg --out shot.jpg`).
2. Replace every `{{...}}` placeholder. Delete the slide types the deck does not need, copy the ones it needs more than once, and put them in the order the story needs. Keep 10 slides or fewer, with the title first and the credits last.
3. Check that no placeholder is left: `grep -c '{{' index.html` prints 0.
4. Run `scripts/preview.sh index.html <out.png>` and read the sheet. Done means: nothing is clipped or overlaps, no title runs past 3 lines, the words on the title slide stay clear of the picture, and every slide makes sense at a glance. Shorten text to fix a slide; do not shrink fonts.
5. Publish with `publish_files`: `index.html`, `film.css`, `film.js`, `scenes.js` and the images.

## Slide types

- **Title**: who presents, the title in 2 to 5 words, one line of message.
- **Title card**: one short line alone on the screen. One or two of these between slides give the deck its trailer rhythm.
- **Numbers**: 3 big numbers, the first one shown largest, of 6 characters or fewer. Every number comes from the user or a source, and `.note` names the source.
- **Before and after**: a split screen. The `.on` half is the new way, or the one you recommend. When the other half is another team's way, write it with respect.
- **Cards**: 3 reasons, roles or lessons.
- **Screenshot**: one image with a caption.
- **List**: 4 to 6 short items.
- **Credits**: cast, tagline, a call-to-action button, and a sequel line that fades in when the roll ends. The roll sets its own length from the content; a click skips it, and reduced motion turns it off.

## Writing

- One message per slide. Short lines with a dry, proud trailer voice.
- Use the user's names and roles as given. Add nicknames only when the user asks.
- When a line is a matter of taste (a tagline, a joke, an emoji), give 3 to 5 options before the edit.
