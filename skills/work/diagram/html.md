# HTML

Read when the picture needs hover, click or filters, or when neither `npx` nor `d2` can run.

- Ship one self-contained `.html` with libraries from `cdnjs.cloudflare.com` at pinned versions (D3 or Mermaid), and open it in the browser to check it. The same page publishes as a Claude Artifact; when the claude-artifacts tools are available, `guide` with topic `diagrams` holds the SVG mechanics.
- On a locked-down machine, write the Mermaid source inside such a page: HTML plus Chrome is the path that always works.
- `render.sh` turns the page into a PNG of 1200x800 at 2x. For another size add `<meta name="render-size" content="1600x900">`.
- An `.html` source gets no SVG, preview or label checks: read the PNG itself, and look for cut or overlapping labels.
