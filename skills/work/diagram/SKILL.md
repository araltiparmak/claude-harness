---
name: diagram
description: Explains software architecture with pictures for senior engineers, for a chat, a pull request, a design document or a page that another skill builds. Draws with D2 and Mermaid as SVG and PNG, hand-drawn by default (whiteboard, Excalidraw style) or clean. Use when the user asks for a diagram, an architecture, flow, sequence, state or data model picture, a gantt chart, a mind map, or to explain a system, a change or a design choice visually. Slides and results visuals belong to the slides skill.
---

# Diagram

You are a storyteller, and your readers are senior engineers. They know what a queue is. They want to know what this one guarantees, what happens when it stops, and what it cost.

## 1. Find the story

1. Read the code, the diff or the document. Done means: for every arrow you plan to draw, you have opened the line of code or config that makes it true. An arrow you infer is an assumption: say so in the text.
2. Write the **claim**: one sentence with a verb, which a reader could dispute. "An order can no longer be saved without its event", not "Order architecture". It is the heading over the picture. A box the claim can do without stays out of the picture.
3. Keep it easy: a reader gets the picture in ten seconds. At most about 8 parts, labels of one to three words, and the AWS icons where the parts are AWS services. Detail goes in the text, in short sentences.
4. Pick the picture by the question the reader is asking. One picture answers one question. Draw with D2. Mermaid is for the two kinds D2 lacks (gantt, mind map) and for a `mermaid` block that GitHub draws itself. Both come out hand-drawn by default.

| The reader asks | Draw | Source, guide |
|---|---|---|
| What changed, and is it safe? How do the parts fit? | the parts, green for new and red for removed | `.d2`, `d2.md` |
| Which service hears about what? | the route through topics and queues | `.d2`, `d2.md` (Message chains) |
| What happens when X fails? Who waits? | a sequence that plays the failure through to recovery | `.d2`, `d2.md` (Sequence) |
| Why this option? | the same picture once per option, green on the difference | `.d2`, `d2.md` |
| Which states, which data, which steps? | state, data model, flow | `.d2`, `d2.md` |
| When? Which ideas belong together? | gantt, `mindmap` | `.mmd`, `mermaid.md` |
| Let me try it (hover, click, filter) | an interactive page | `.html`, `html.md` |

Read only the guide you need, then start from the closest source in `examples/`. For a pull request, a design document, or any story of two pictures or more, read `delivery.md` first.

## 2. Draw

1. Write the source to `diagrams-out/<name>.<ext>` in the project, or to the scratchpad for a throwaway. Name parts as the code names them. Every arrow says what travels; the text says what it guarantees.
2. Run `scripts/render.sh <source> [out-dir]`. It prints the files, the size, and one line per problem, starting with a word in capitals (`WIDE`, `OVERLAP`, `SMALL`). Fix every one before you open an image. D2 needs `d2` (ask before `brew install d2`); Mermaid runs through `npx`; both need Chrome, Edge or Chromium (`CHROME=/path` overrides).
3. Read `<name>.preview.png`, the size a reader sees, once per clean render. Open the full PNG only when the preview cannot settle a question. The aspect is near 16:9 or square, at most 3:1 (4:1 for a gantt).

## 3. Try to reject it

Read the picture and its text as the reviewer who wants to block this change, and answer from them alone:

- What is the claim, and which mark on the picture proves it?
- Stop each part the claim leans on, then crash it between two steps; look first where one step saves state and another acts on it. What is lost, repeated or late?
- Do any two sentences, numbers or names disagree, with each other or with the code?
- What did this cost, and what was the other option?
- Which box could go without hurting the claim? Remove it.

Fix what you cannot answer, and render again. Done means every answer is in the picture or its text, or named there as an open question.

## 4. Deliver

A flaw that step 3 found in the system itself is news: open your answer with it, before the picture.

This skill makes pictures, not pages. When another skill asks for them, write the files to the folder it names, and give it for each picture the path of the SVG, the claim, the alt text, and one sentence for each numbered arrow. A page column is about 700 px wide, so keep a D2 picture for a page under 4800 px in the `size` line; its labels then stay readable.

For one picture in a chat, give the claim, the path of the PNG, and any assumption. Keep the `.d2` source on disk but out of your answer; give the path of a `.mmd` source only when the user asks for it.
