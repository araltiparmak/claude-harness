#!/usr/bin/env bash
# Draw every slide of a trailer deck on one sheet.
# Usage: preview.sh <index.html> <out.png> [slide size, default 1280x720]
set -euo pipefail

deck="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
png="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
size="${3:-1280x720}"; w="${size%x*}"; h="${size#*x}"
chrome="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
[[ -x "$chrome" ]] || { echo "no Chrome found: set CHROME=/path/to/browser" >&2; exit 1; }

count="$(grep -c '<section class="slide' "$deck")"
rows=$(((count + 1) / 2))
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
{
  echo "<body style='margin:0;display:grid;grid-template-columns:${w}px ${w}px;gap:12px;background:#777;zoom:.6'>"
  for ((i = 1; i <= count; i++)); do echo "<iframe src='file://$deck#slide-$i' style='width:${w}px;height:${h}px;border:0'></iframe>"; done
} > "$tmp/sheet.html"

rm -f "$png"
# Reduced motion shows the credits in place, not mid-roll.
"$chrome" --headless --hide-scrollbars --allow-file-access-from-files --force-prefers-reduced-motion --virtual-time-budget=6000 \
  --window-size="$(((2 * w + 12) * 6 / 10)),$((rows * (h + 12) * 6 / 10))" \
  --screenshot="$png" "file://$tmp/sheet.html" >/dev/null 2>&1 || true   # judged by the check below
[[ -s "$png" ]] || { echo "preview.sh: nothing was drawn for $deck" >&2; exit 1; }
echo "$png"
