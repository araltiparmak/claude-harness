---
name: diagram
description: Draws technical diagrams with Mermaid and D2 as SVG and PNG, clean or hand-drawn (whiteboard, Excalidraw style). Use when the user asks for a diagram, an architecture, flow, sequence, state or data model picture, a gantt chart, a mind map, or a diagram image for a PR or doc. Slides and results visuals belong to the slides skill.
---

# Diagram

Write a source file, render it, fix what the checks print, look at the preview, repeat.

## Pick the tool

| Job | Source | Read |
|---|---|---|
| Flow, sequence, ER, state, gantt, topic tree (`mindmap`) | `.mmd` (Mermaid) | `mermaid.md` |
| Architecture, nested groups, AWS with its service icons, any hand-drawn look | `.d2` (D2) | `d2.md` |
| Services passing messages in a chain | `.d2` for the route, `.mmd` for the sequence | `d2.md` (Message chains), `mermaid.md` |
| Hover, click, filters, or a machine where nothing can be installed | `.html` | `html.md` |

Read only the file for the tool you picked, then start from the closest source in `examples/`. Flows run left to right.

## Steps

1. Check the tool. Every render needs Chrome, Edge or Chromium; `render.sh` finds it, and `CHROME=/path` overrides. D2 needs `d2`: ask before `brew install d2`. Mermaid runs through `npx` with no install.
2. Write the source to `diagrams-out/<name>.<ext>` in the project, or the scratchpad when the user wants a throwaway.
3. Run `scripts/render.sh <source> [out-dir]`. It prints the files, the size, and one line per problem that starts with a word in capitals (`WIDE`, `OVERLAP`, `SMALL`). Fix every one and render again before you open an image.
4. Read `<name>.preview.png`, once per clean render: it shows the size a reader sees, for about half the tokens of the full PNG. Open the full PNG only when the preview cannot settle a question. Done means: the picture shows the mechanism the user asked for, every edge label stands clear of boxes and other lines, and the aspect is near 16:9 or square, at most 3:1 (4:1 for a gantt or timeline).
5. Report the path of the PNG. Keep the `.d2` source on disk but out of your answer, both its path and its content. Give the path of a `.mmd` source only when the user asks for it.

## Delivery

PNG is the default; the SVG beside it is for PRs and docs that zoom. In a pull request GitHub draws fenced `mermaid` blocks itself, but not D2:

- **D2**: attach the SVG, which zooms without blur, plus the PNG. `gh pr create|edit|comment --attach file.svg` uploads it (gh 2.99 or newer) and rewrites a `![alt](./file.svg)` reference in the body to the uploaded asset. Commit the `.d2` source too.
- **Mermaid**: a fenced `mermaid` block in the description, so the source stays reviewable. GitHub uses its own theme, so set the colours in the source (`mermaid.md`, Colour).
- **Architecture without an image**: a Mermaid `flowchart` with `subgraph` groups. It has no service icons.
