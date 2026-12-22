# Delivery

Read when the picture goes into a pull request, a design document or an Artifact. All three start from one file: `diagrams-out/<name>/story.md`, with its sources and SVGs beside it. Start from `examples/outbox/`.

## The story file

- `#` is the claim. The first paragraph says what hurts today and what changes, in at most three sentences.
- Each `##` is a smaller claim, and its picture proves it. Read alone, the headings tell the whole story.
- A picture is a line of its own, `![what it shows](./name.svg)`. The alt text says what a reader who cannot see it needs.
- One short line above the first picture is its key, such as "Green is new, red is removed."
- Below the picture, a numbered list walks through it. Item 1 explains the arrow labelled `1. ...`, and so on: one or two short sentences on why, or on what a crash there does, then the file.
- Cut words until the page reads in a minute. A sentence that repeats the picture goes.
- The same part has the same name, and the same colour where the tool allows it, in every picture.
- End with what it costs, what was not chosen and why, and the open questions.

## Pull request

The reader has the diff open and asks "what changed, and can it hurt us?" One picture, at most two; the numbered steps are the order in which to read the diff.

- The claim is the PR title, so the body starts below `#`.
- `gh pr create|edit --body-file <body.md> --attach <name>.svg` uploads the picture and rewrites its reference (gh 2.99 or newer). Commit the `.d2` source.
- Mermaid can go in as a fenced `mermaid` block, which reviewers can comment on. GitHub draws it in its own theme (`mermaid.md`, Colour).
- No image possible: a Mermaid `flowchart` with `subgraph` groups shows an architecture without icons.

## Design document

The reader decides whether to build it. Go from far to near, at most four pictures: the system today and where it hurts, the same picture with the change, the hard part up close, the worst failure played through. Draw a rejected option only when the difference is a shape; otherwise one sentence says why it lost. Give a number only with its source.

## Artifact

`scripts/page.mjs`, run in the folder of `story.md`, writes `page.html` there: the same story, with the pictures on a white sheet, and numbered steps that light up their arrows and parts. The page is often read in a panel about 700 px wide: `SMALL` means the labels would shrink too far there. `NOSTEP` means the list and the arrow numbers do not match. Publish it with the claude-artifacts tools (`publish_files`, as `index.html`), and give the page a title of 2 to 4 words. Edit `story.md` and build again; never edit `page.html`.
