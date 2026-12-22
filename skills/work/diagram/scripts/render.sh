#!/usr/bin/env bash
# Draw a .d2 or .mmd source as SVG and PNG, hand-drawn; SKETCH=0 draws it clean.
# Usage: render.sh <file.d2|.mmd> [out-dir]   (out-dir defaults to ./diagrams-out)
# Prints the files, the size, and what check.mjs finds wrong with the picture. <name>.preview.png is the one to
# read: the picture as a reader sees it, in a page column 700 px wide.
set -euo pipefail

# The mermaid-cli release npx runs when mmdc is not installed. Pinned so a new or
# compromised release never runs unreviewed; to update, check the changelog and
# change the number: https://github.com/mermaid-js/mermaid-cli/releases
MERMAID_CLI_VERSION="12.2.0"

find_chrome() {
  for c in "${CHROME:-}" \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" \
    google-chrome chromium chromium-browser microsoft-edge; do
    [[ -n "$c" ]] && { [[ -x "$c" ]] || command -v "$c" >/dev/null 2>&1; } && { echo "$c"; return; }
  done
  echo "no Chrome/Edge found: set CHROME=/path/to/browser" >&2; exit 1
}

src="${1:?usage: render.sh <file.d2|.mmd> [out-dir]}"
out="${2:-diagrams-out}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
base="$(basename "${src%.*}")"
svg="$out/$base.svg" png="$out/$base.png" preview="$out/$base.preview.png"
here="$(cd -P "$(dirname "$0")" && pwd -P)"   # physical path: the skill is symlinked into ~/.claude/skills
skill="$(dirname "$here")"
chrome="$(find_chrome)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
rm -f "$svg" "$png" "$preview"   # a failed run leaves no old picture behind

# Write a page that shows the SVG at a width and height: page <width> <height>
page() {
  local width="$1" height="$2"
  printf '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}body>svg{display:block;width:%spx;height:%spx;max-width:none!important}</style>' "$width" "$height"
  sed '1s/^<?xml[^>]*?>//' "$svg"
}
# Take a picture of a page: shot <page> <png> <width> <height> <pixels per px> [more flags]
shot() {
  local from="$1" to="$2" width="$3" height="$4" density="$5"; shift 5
  "$chrome" --headless --disable-gpu --hide-scrollbars --virtual-time-budget=5000 --window-size="$width,$height" \
    --force-device-scale-factor="$density" --screenshot="$to" "$@" "file://$from" 2>/dev/null
}
# Sets w and h, the size of the SVG.
measure() {
  read -r w h < <(grep -o 'viewBox="[^"]*"' "$svg" | head -1 | tr -d '"' | awk '{ printf "%d %d\n", $3 + .99, $4 + .99 }') ||
    { echo "render.sh: $svg has no size" >&2; exit 1; }
}

case "${src##*.}" in
  d2)
    # ICONS/ in a source stands for the local icon folder; an icon that is not there yet is fetched once.
    while IFS= read -r icon; do
      [[ -s "$skill/icons/$icon.svg" ]] || "$here/fetch-icons.sh" >/dev/null || true
      [[ -s "$skill/icons/$icon.svg" ]] ||
        { echo "no icon $icon; known: $(cut -f1 "$here/icons.tsv" | paste -sd' ' -)" >&2; exit 1; }
    done < <(grep -o 'ICONS/[a-z0-9/-]*\.svg' "$src" | sed 's|ICONS/||; s|\.svg$||' | sort -u)
    # `...@style` in a source finds style.d2 beside it, so both go into the temp folder.
    sed "s|ICONS/|$skill/icons/|g" "$src" > "$tmp/$base.d2"
    cp "$skill/style.d2" "$tmp/"
    # ELK's own gap between columns makes a left-to-right route too wide.
    flags=(--elk-nodeNodeBetweenLayers=20 --elk-edgeNodeBetweenLayers=10)
    [[ "${SKETCH:-1}" != 0 ]] || flags+=(--sketch=false)
    for to in "$svg" "$png"; do
      scale=(); [[ "$to" == "$svg" ]] || scale=(--scale 1)   # a D2 PNG at scale 1 has two pixels per px
      d2 "${flags[@]}" ${scale[@]+"${scale[@]}"} "$tmp/$base.d2" "$to" 2>"$tmp/d2.log" || { cat "$tmp/d2.log" >&2; exit 1; }
    done
    measure
    ;;
  mmd)
    printf '{"executablePath":"%s","args":["--no-sandbox"]}' "$chrome" > "$tmp/puppeteer.json"
    cp "$src" "$tmp/in.mmd"
    # D2 carries the handwriting font: a drawing that holds every character of the source gives it to us
    # (\044 and \140 are the dollar sign and the backtick, which D2 would read as code).
    if [[ "${SKETCH:-1}" != 0 ]] && command -v d2 >/dev/null 2>&1; then
      { printf 'x: "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ '; tr -d '\r\n"\\{}|\044\140' < "$src"; printf '" { style.bold: false }\n'; } \
        | d2 --sketch --layout=dagre - - 2>/dev/null | grep -o 'font/woff2;base64,[^)]*' | head -1 | cut -d, -f2 | base64 -d > "$tmp/hand.woff2"
    fi
    if command -v mmdc >/dev/null 2>&1; then with=(); else with=(npx -y -p "@mermaid-js/mermaid-cli@$MERMAID_CLI_VERSION"); fi
    (cd "$tmp" && PUPPETEER_SKIP_DOWNLOAD=1 ${with[@]+"${with[@]}"} node "$here/mermaid.mjs")
    # Mermaid gives every picture the id my-svg; its own name keeps two pictures on one page apart.
    sed "s/my-svg/diagram-${base//[^a-zA-Z0-9]/-}/g" "$tmp/out.svg" > "$svg"
    measure
    # The PNG is drawn from the SVG: mermaid-cli shrinks a wide picture to its 800 px page.
    page "$w" "$h" > "$tmp/full.html"
    shot "$tmp/full.html" "$png" "$w" "$h" 2 >/dev/null || true   # judged by the PNG check below
    ;;
  *) echo "render.sh draws .d2 and .mmd, not $src" >&2; exit 2 ;;
esac

[[ -s "$png" ]] || { echo "render.sh: no PNG was written for $src" >&2; exit 1; }
printf '%s\n' "$svg" "$png" "$preview"
awk -v w="$w" -v h="$h" 'BEGIN { printf "size %d x %d (%.1f:1)\n", w, h, w / h }'

# One browser run takes the preview and prints the page, which holds the report.
read -r pw ph < <(awk -v w="$w" -v h="$h" 'BEGIN { s = 700 / w; if (1000 / h < s) s = 1000 / h; if (s > 1) s = 1; printf "%d %d\n", w * s + .5, h * s + .5 }')
{ page "$pw" "$ph"; printf '<pre id="report" hidden>\n\nUNCHECKED check.mjs stopped before its end\n</pre><script type="module">\n'; cat "$here/check.mjs"; printf '</script>\n'; } > "$tmp/check.html"
report="$(shot "$tmp/check.html" "$preview" "$pw" "$ph" 1 --dump-dom | sed -n '/<pre id="report"/,/<\/pre>/p' | sed '1d;$d; s/&lt;/</g; s/&gt;/>/g; s/&amp;/\&/g')"
[[ -n "$report" && -s "$preview" ]] || { echo "render.sh: the check did not run for $svg" >&2; exit 1; }
echo "$report"
