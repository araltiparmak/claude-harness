#!/usr/bin/env bash
# Check a rendered SVG without reading it, and write a small preview PNG to read instead.
# Usage: check.sh <file.svg> <preview.png>
# The preview fits the picture in 1000 x 1000 px: about the size a reader sees in a PR or doc.
# Prints one line per problem: BLANK, CLIPPED (text cut off or outside the picture),
# OVERLAP (two labels on top of each other, or touching on one line), BADGE (a step number on a label),
# CROSSES (a box border runs through a label), STRUCK (a D2 arrow runs through a label that is not its own),
# SMALL (text under 10 px in the preview).
set -euo pipefail

svg="${1:?usage: check.sh <file.svg> <preview.png>}"
preview="${2:?usage: check.sh <file.svg> <preview.png>}"
here="$(cd -P "$(dirname "$0")" && pwd -P)"
chrome="$("$here/render.sh" --find-chrome)"

# Preview size from the first viewBox: fit in 1000 x 1000, never larger than the picture.
read -r pw ph < <(head -c 4000 "$svg" | grep -o 'viewBox="[^"]*"' | head -1 | tr -d '"' | awk '{ print $3, $4 }' |
  awk '{ s = 1000 / ($1 > $2 ? $1 : $2); if (s > 1) s = 1; printf "%d %d\n", $1 * s + .5, $2 * s + .5 }')
[[ -n "${pw:-}" ]] || { echo "BLANK no viewBox in $svg"; exit 0; }

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
page="$tmp/check.html"
{
  printf '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff}#pic>svg{display:block;width:%spx;height:%spx;max-width:none}</style><div id="pic">' "$pw" "$ph"
  sed '1s/^<?xml[^>]*?>//' "$svg"
  cat <<'EOF'
</div><pre id="report"></pre><script>
{
  const svg = document.querySelector('#pic > svg'), box = svg.getBoundingClientRect();
  const vb = svg.viewBox.baseVal, scale = vb && vb.width ? box.width / vb.width : 1;
  const out = [], name = s => '"' + s.trim().replace(/\s+/g, ' ').slice(0, 40) + '"';
  const labels = [];
  // SVG <text> (D2, Mermaid sequence) and HTML labels inside <foreignObject> (Mermaid flowchart).
  for (const t of svg.querySelectorAll('text')) {
    if (!t.textContent.trim() || t.closest('foreignObject')) continue;
    labels.push({ text: t.textContent, el: t, r: t.getBoundingClientRect(), size: parseFloat(getComputedStyle(t).fontSize) * scale });
  }
  for (const fo of svg.querySelectorAll('foreignObject')) {
    if (!fo.textContent.trim()) continue;
    const range = document.createRange(); range.selectNodeContents(fo);
    const r = range.getBoundingClientRect(), f = fo.getBoundingClientRect();
    const el = fo.querySelector('span,p,div') || fo;
    labels.push({ text: fo.textContent, r, size: parseFloat(getComputedStyle(el).fontSize) * scale });
    if (r.width > f.width + 2 || r.height > f.height + 2) out.push('CLIPPED ' + name(fo.textContent) + ' is larger than its label box');
  }
  const shown = labels.filter(l => l.r.width > 0 && l.r.height > 0);
  if (!shown.length || /syntax error/i.test(svg.textContent)) out.push('BLANK no labels drawn, or a syntax error picture');
  for (const l of shown) {
    if (l.r.left < box.left - 1 || l.r.top < box.top - 1 || l.r.right > box.right + 1 || l.r.bottom > box.bottom + 1)
      out.push('CLIPPED ' + name(l.text) + ' runs outside the picture');
  }
  for (let i = 0; i < shown.length; i++) for (let j = i + 1; j < shown.length; j++) {
    const a = shown[i].r, b = shown[j].r;
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    // Labels on one line that cross or sit under 3 px apart, so they read as one; two lines of one
    // note stacked closely do not count.
    if (w > -3 && h > 0.5 * Math.min(a.height, b.height))
      out.push('OVERLAP ' + name(shown[i].text) + ' and ' + name(shown[j].text) + (w > 0 ? '' : ' (under 3 px apart)'));
  }
  // A Mermaid step badge is a circle about 20 units wide around its number.
  for (const n of svg.querySelectorAll('text.sequenceNumber')) {
    const q = n.getBoundingClientRect(), cx = (q.left + q.right) / 2, cy = (q.top + q.bottom) / 2, rad = 10 * scale;
    for (const l of shown) if (l.text !== n.textContent && l.r.left < cx + rad && l.r.right > cx - rad && l.r.bottom > cy - rad + 1 && l.r.top < cy + rad - 1)
      out.push('BADGE ' + name(n.textContent) + ' covers ' + name(l.text));
  }
  // A label partly inside and partly outside a box has the box's border running through it.
  // Mermaid's background bands (class rect: `box` and `rect` in a sequence) do not count: messages cross them.
  for (const s of svg.querySelectorAll('rect:not(.rect)')) {
    const css = getComputedStyle(s), b = s.getBoundingClientRect();
    if (css.stroke === 'none' || !parseFloat(css.strokeWidth) || b.width < 20 || b.height < 20) continue;
    for (const { text, r } of shown) {
      const meets = r.right > b.left + 1 && r.left < b.right - 1 && r.bottom > b.top + 1 && r.top < b.bottom - 1;
      const inside = r.left >= b.left - 1 && r.right <= b.right + 1 && r.top >= b.top - 1 && r.bottom <= b.bottom + 1;
      if (meets && !inside) out.push('CROSSES ' + name(text) + ' runs over the border of a box: shorten the label or break it with \\n');
    }
  }
  // A D2 arrow may run under its own label, which D2 cuts out of the line, but not through another one.
  // The lifelines of a sequence, whose id ends in ` -- )[0]`, run behind the notes and do not count.
  const lifeline = p => { try { return / -- \)\[\d+\]$/.test(atob(p.closest('g[class]').classList[0])) } catch { return false } };
  for (const p of svg.querySelectorAll('path.connection')) {
    if (lifeline(p)) continue;
    const m = p.getScreenCTM(), length = p.getTotalLength(), hit = new Set();
    for (let d = 0; d <= length; d += 4) {
      const { x, y } = p.getPointAtLength(d).matrixTransform(m);
      for (const l of shown) if (l.el && l.el.parentNode !== p.parentNode && x > l.r.left && x < l.r.right && y > l.r.top + 1 && y < l.r.bottom - 1) hit.add(l);
    }
    for (const l of hit) out.push('STRUCK an arrow runs through ' + name(l.text) + ': move that label with label.near, or turn the direction');
  }
  // Step numbers (one or two characters) may be small.
  const small = shown.filter(l => l.size < 10 && l.text.trim().length > 2).sort((a, b) => a.size - b.size);
  if (small.length) out.push('SMALL ' + small.length + ' labels under 10 px in the preview, smallest ' + small[0].size.toFixed(1) + ' px ' + name(small[0].text) + ': make the picture narrower or split it');
  document.getElementById('report').textContent = ['CHECK', 'BEGIN'].join('-') + '\n' + [...new Set(out)].slice(0, 12).join('\n') + '\n' + ['CHECK', 'END'].join('-');
}
</script>
EOF
} > "$page"

run() { "$chrome" --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --virtual-time-budget=5000 "$@" "file://$page" 2>/dev/null; }
run --window-size="$pw,$ph" --screenshot="$preview" >/dev/null || true
[[ -s "$preview" ]] && echo "$preview"
run --dump-dom | sed -n '/CHECK-BEGIN/,/CHECK-END/p' | sed '1d;$d' | sed '/^$/d' | sed 's/&quot;/"/g; s/&amp;/\&/g; s/&lt;/</g; s/&gt;/>/g'
