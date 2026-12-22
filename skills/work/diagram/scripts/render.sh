#!/usr/bin/env bash
# Render a diagram source to PNG (and SVG where the tool supports it).
# Usage: render.sh <file.mmd|.d2|.html> [out-dir]   (out-dir defaults to ./diagrams-out)
# D2 and Mermaid come out hand-drawn; SKETCH=0 draws them clean.
# Ends with check.sh: a <name>.preview.png to read, and one line per problem it found.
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

[[ "${1:-}" == --find-chrome ]] && { find_chrome; exit 0; }   # check.sh asks for the browser here

src="${1:?usage: render.sh <file.mmd|.d2|.html> [out-dir]}"
out="${2:-diagrams-out}"
mkdir -p "$out"; out="$(cd "$out" && pwd)"
base="$(basename "${src%.*}")"
ext="${src##*.}"
here="$(cd -P "$(dirname "$0")" && pwd -P)"   # physical path: the skill is symlinked into ~/.claude/skills
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT   # mktemp -d: the same on macOS and Linux

case "$ext" in
  mmd)
    chrome="$(find_chrome)"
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
    sed "s/my-svg/diagram-${base//[^a-zA-Z0-9]/-}/g" "$tmp/out.svg" > "$out/$base.svg"
    # The PNG is drawn from the SVG at its own size, 2x: mermaid-cli shrinks a wide picture to its 800 px page.
    read -r w h < <(grep -o 'viewBox="[^"]*"' "$out/$base.svg" | head -1 | tr -d '"' | awk '{ printf "%d %d\n", $3 + .99, $4 + .99 }')
    { printf '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#fff}body>svg{display:block;width:%spx;height:%spx;max-width:none!important}</style>' "$w" "$h"
      cat "$out/$base.svg"; } > "$tmp/png.html"
    "$chrome" --headless --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
      --window-size="$w,$h" --screenshot="$out/$base.png" "file://$tmp/png.html" >/dev/null 2>&1 || true   # judged by the PNG check below
    ;;
  d2)
    # D2_LAYOUT wins, then the source's own `layout-engine:` (d2-config), then TALA.
    layout="${D2_LAYOUT:-$(sed -n 's/.*layout-engine: *\([a-z]*\).*/\1/p' "$src" | head -1)}"
    layout="${layout:-tala}"
    lflags=(--layout="$layout")
    # ELK's default gap between columns makes a left-to-right route too wide, more so in handwriting.
    [[ "$layout" == elk ]] && lflags+=(--elk-nodeNodeBetweenLayers=20 --elk-edgeNodeBetweenLayers=10)
    d2src="$src"
    # ICONS/ in the source stands for the local icon folder: fetch once, then work offline.
    # `...@style` imports the house look, so a copy of style.d2 goes beside the copied source.
    if grep -q 'ICONS/\|^\.\.\.@style' "$src"; then
      if grep -q 'ICONS/' "$src"; then "$here/fetch-icons.sh" >/dev/null; fi   # failures still print
      d2src="$tmp/$base.d2"
      sed "s|ICONS/|$here/../icons/|g" "$src" > "$d2src"
      cp "$here/../style.d2" "$tmp/style.d2"
    fi
    sketch=(--sketch); [[ "${SKETCH:-1}" == 0 ]] && sketch=()   # hand-drawn unless SKETCH=0
    draw() { d2 "${lflags[@]}" ${sketch[@]+"${sketch[@]}"} --pad 48 "$@" 2>"$tmp/d2.log" || { cat "$tmp/d2.log" >&2; exit 1; }; }
    draw "$d2src" "$out/$base.svg"
    draw --scale 2 "$d2src" "$out/$base.png"
    ;;
  html)
    chrome="$(find_chrome)"
    size="$(sed -n 's/.*name="render-size" content="\([0-9]*x[0-9]*\)".*/\1/p' "$src" | head -1)"
    size="${size:-1200x800}"
    abs="$(cd "$(dirname "$src")" && pwd)/$(basename "$src")"
    "$chrome" --headless --disable-gpu --hide-scrollbars \
      --screenshot="$out/$base.png" --window-size="${size/x/,}" \
      --run-all-compositor-stages-before-draw --virtual-time-budget=10000 \
      --force-device-scale-factor=2 "file://$abs" >/dev/null 2>&1 || true   # judged by the PNG check below
    ;;
  *) echo "unsupported extension: .$ext" >&2; exit 2 ;;
esac

[[ -s "$out/$base.png" ]] || { echo "render.sh: no PNG was written for $src" >&2; exit 1; }
for f in "$out/$base".png "$out/$base".svg; do [[ -f "$f" ]] && echo "$f"; done

# Size and aspect, so a picture that breaks the aspect rule is fixed before anyone reads it.
read -r w h < <(file "$out/$base.png" | sed -n 's/.* \([0-9]*\) x \([0-9]*\),.*/\1 \2/p')
if [[ -n "${w:-}" ]]; then
  ratio="$(awk -v w="$w" -v h="$h" 'BEGIN { printf "%.1f", w / h }')"
  echo "size $w x $h ($ratio:1)"
  max=3; grep -qE '^ *(gantt|timeline)' "$src" && max=4
  awk -v r="$ratio" -v m="$max" 'BEGIN { exit !(r > m) }' && echo "WIDE wider than $max:1"
fi
# Labels and the preview to read; an HTML source has no SVG, so its PNG is read as it is.
[[ -f "$out/$base.svg" ]] && "$here/check.sh" "$out/$base.svg" "$out/$base.preview.png"
exit 0
