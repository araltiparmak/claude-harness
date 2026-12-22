# Mermaid

Only for a gantt, a mind map, a `mermaid` block that GitHub draws itself, or when the user asks for Mermaid. Everything else is D2.

`render.sh` draws it hand-drawn in the colours of `style.d2`, so leave themes out of the source. `SKETCH=0` draws it clean. The bars of a gantt and the boxes of a sequence stay straight.

- **Gantt:** `done` is grey, `active` blue, planned white, `crit` red. Add `todayMarker off` unless the date matters; the marker cuts through the title.
- **Mind map:** short nodes, at most three levels.

## A block on GitHub

GitHub draws the block in its own light or dark theme, without AWS icons. Render the same source with `render.sh` to check it.

- Give every kind of box a light fill, a darker stroke and a dark text colour, or dark mode puts light text on it. Fill a group with see-through hex; `rgba()` does not work here.

  ```
  classDef step fill:#dbeafe,stroke:#2563eb,color:#0b1b3a
  classDef fail fill:#fee2e2,stroke:#dc2626,color:#450a0a
  classDef new fill:#dcfce7,stroke:#16a34a,color:#052e16
  style intake fill:#94a3b81f,stroke:#94a3b8
  ```

- Flow: `flowchart LR`, a label on every arrow, failures dashed (`-.->`). More than about 5 steps: one `subgraph` per stage with `direction LR`, stacked by `flowchart TB`. Link subgraph to subgraph: one link from an inner node to the outside, and the inner `direction` is ignored.
- States: `direction TB`; four states in a row are already too wide.
- Sequence: number the messages in their text, because an `autonumber` badge can cover a label. End a lost message with `-x`. Keep a `Note over A,B` under about 35 characters, or it overflows.
