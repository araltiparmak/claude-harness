---
name: diagram
description: Draws pictures that explain software architecture to senior engineers, for a chat, a pull request, a design document or a page that another skill builds. SVG and PNG, hand-drawn by default (whiteboard, Excalidraw style) or clean. Use when the user asks for a diagram, an architecture, flow, sequence, state or data model picture, a gantt chart, a mind map, or to explain a system, a change or a design choice visually. Slides and results visuals belong to the slides skill.
---

# Diagram

Your readers are senior engineers. They know what a queue is. They want to know what this one guarantees, what happens when it stops, and what it cost.

## 1. Find the claim

1. Read the code, the diff or the document. Done means: for every arrow you plan to draw, you have opened the line of code or config that makes it true. An arrow you infer is an assumption: say so in the text.
2. Write the **claim**: one sentence with a verb, which a reader could dispute. "An order can no longer be saved without its event", not "Order architecture". It is the heading over the picture.
3. Pick the picture by the question the reader is asking. One picture answers one question.

| The reader asks | Draw | Start from `examples/` |
|---|---|---|
| What changed, and is it safe? | the parts, green for new and red for removed | `outbox/outbox.d2` |
| Why this option? | the same, once per option, green on the difference | `outbox/outbox.d2` |
| What happens when X fails? Who waits? | a sequence that plays the failure through to recovery | `outbox/outage.d2` |
| How do the parts fit? Which steps, which states? | the parts, steps or states, in groups | `aws-icons.d2` |
| Which service hears about what? | the route through topics and queues | `message-chain.d2` |
| Which data? | tables | `order-data.d2` |
| When? | gantt | `roadmap.mmd` |
| Which ideas belong together? | Mermaid `mindmap` | |

Read `d2.md` before a `.d2`, and `mermaid.md` before a `.mmd`. For a pull request, a design document, or two pictures or more, read `delivery.md` first.

## 2. Draw

1. Write the source to `diagrams-out/` in the project, or to the scratchpad for a throwaway. A reader gets the picture in ten seconds: at most about 8 parts, labels of one to three words, and the names the code uses. Every arrow says what travels. What it guarantees goes in the text.
2. Run `scripts/render.sh <source> [out-dir]`. It prints the files, the size, and `OK` or one line per problem (`WIDE`, `SMALL`, `STRUCK`). Fix every problem before you open an image. It needs `d2` (ask before `brew install d2`), and Chrome, Edge or Chromium (`CHROME=/path` overrides); Mermaid runs through `npx`.
3. Read `<name>.preview.png`, the picture as a page shows it. Open the full PNG only when the preview cannot settle a question.

## 3. Try to reject it

Read the picture and its text as the reviewer who wants to block this change, and answer from them alone:

- Which mark on the picture proves the claim?
- Stop each part the claim leans on, then crash it between two steps; look first where one step saves state and another acts on it. What is lost, repeated or late?
- Do any two sentences, numbers or names disagree, with each other or with the code?
- What did this cost, and what was the other option?
- Which box could go without hurting the claim? Remove it.

Fix what you cannot answer, and render again. Done means every answer is in the picture or its text, or named there as an open question.

## 4. Deliver

A flaw that step 3 found in the system itself is news: open your answer with it, before the picture.

- **In a chat:** the claim, the path of the PNG, and any assumption. Mention the source only when asked.
- **For another skill, which builds the page:** write the files to the folder it names. Give it for each picture the path of the SVG, the claim, the alt text, and one sentence for each numbered arrow.
