// Look for drawing mistakes. render.sh puts this script on a page after the SVG, which is drawn at the size a reader
// sees, and prints the report: `OK`, or one line per problem.
//   BLANK    nothing was drawn
//   WIDE     wider than 3:1, or 4:1 for a gantt
//   SMALL    a label under 10 px
//   CLIPPED  a label cut off, or outside the picture
//   OVERLAP  two labels on top of each other, or touching on one line
//   CROSSES  the border of a box runs through a label
//   STRUCK   a D2 arrow runs through a label that is not its own
const svg = document.querySelector('body > svg'), box = svg.getBoundingClientRect();
const scale = box.width / svg.viewBox.baseVal.width;
const out = [], name = text => '"' + text.trim().replace(/\s+/g, ' ').slice(0, 40) + '"';

// Labels are SVG <text>, or HTML inside <foreignObject> (Mermaid flowchart).
const labels = [];
for (const el of svg.querySelectorAll('text, foreignObject')) {
  if (!el.textContent.trim() || el.parentNode.closest('foreignObject')) continue;
  const html = el.tagName === 'foreignObject', own = el.getBoundingClientRect();
  let r = own;
  if (html) {
    const range = document.createRange(); range.selectNodeContents(el);
    r = range.getBoundingClientRect();
    if (r.width > own.width + 2 || r.height > own.height + 2) out.push(`CLIPPED ${name(el.textContent)} is larger than its label box`);
  }
  const size = Number.parseFloat(getComputedStyle(html && el.querySelector('span,p,div') || el).fontSize) * scale;
  if (r.width && r.height) labels.push({ el, text: el.textContent, r, size });
}

if (!labels.length) out.push('BLANK no labels were drawn');

const ratio = box.width / box.height, widest = svg.getAttribute('aria-roledescription') === 'gantt' ? 4 : 3;
if (ratio > widest) out.push(`WIDE ${ratio.toFixed(1)}:1, more than ${widest}:1: stack the parts or shorten the labels`);

// Step numbers (one or two characters) may be small.
const small = labels.filter(l => l.size < 10 && l.text.trim().length > 2).sort((a, b) => a.size - b.size);
if (small.length) out.push(`SMALL ${small.length} labels under 10 px in a page, smallest ${small[0].size.toFixed(1)} px ${name(small[0].text)}: make the picture narrower or split it`);

for (const { text, r } of labels) {
  if (r.left < box.left - 1 || r.top < box.top - 1 || r.right > box.right + 1 || r.bottom > box.bottom + 1)
    out.push(`CLIPPED ${name(text)} runs outside the picture`);
}

// On one line, labels under 2 px apart read as one. Two lines of one note, stacked closely, do not count.
labels.forEach(({ text, r: a }, i) => {
  for (const { text: other, r: b } of labels.slice(i + 1)) {
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (w > -2 && h > 0.5 * Math.min(a.height, b.height)) out.push(`OVERLAP ${name(text)} and ${name(other)}`);
  }
});

// Mermaid's background bands (class rect: `box` and `rect` in a sequence) do not count: messages cross them.
for (const s of svg.querySelectorAll('rect:not(.rect)')) {
  const css = getComputedStyle(s), b = s.getBoundingClientRect();
  if (css.stroke === 'none' || !Number.parseFloat(css.strokeWidth) || b.width < 20 || b.height < 20) continue;
  for (const { text, r } of labels) {
    const meets = r.right > b.left + 1 && r.left < b.right - 1 && r.bottom > b.top + 1 && r.top < b.bottom - 1;
    const inside = r.left >= b.left - 1 && r.right <= b.right + 1 && r.top >= b.top - 1 && r.bottom <= b.bottom + 1;
    if (meets && !inside) out.push(`CROSSES ${name(text)} runs over the border of a box: shorten the label or break it into two lines`);
  }
}

// D2 cuts an arrow's own label out of its line. The lifelines of a sequence, whose id ends in ` -- )[0]`, run behind
// the notes and do not count.
const lifeline = path => { try { return / -- \)\[\d+\]$/.test(atob(path.closest('g[class]').classList[0])) } catch { return false } };
for (const path of svg.querySelectorAll('path.connection')) {
  if (lifeline(path)) continue;
  const toPage = path.getScreenCTM(), length = path.getTotalLength(), hit = new Set();
  for (let d = 0; d < length; d += 4) {
    const { x, y } = path.getPointAtLength(d).matrixTransform(toPage);
    for (const { el, text, r } of labels)
      if (el.parentNode !== path.parentNode && x > r.left && x < r.right && y > r.top + 1 && y < r.bottom - 1) hit.add(text);
  }
  for (const text of hit) out.push(`STRUCK an arrow runs through ${name(text)}: move that label with label.near, or turn the direction`);
}

document.getElementById('report').textContent = '\n' + ([...new Set(out)].slice(0, 12).join('\n') || 'OK') + '\n';
