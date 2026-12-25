#!/usr/bin/env bash
set -euo pipefail

# Checks the repo is consistent. Runs in CI on every push and pull request, and
# locally with scripts/check/check.sh. Prints every problem, then exits 1 if any.

cd "$(dirname "$0")/../.."
fail=0
problem() { echo "FAIL: $*"; fail=1; }

# Every skill: SKILL.md with front matter, name matching the folder, a description.
# A folder with SKILL.md is a skill, at any depth; a folder without one is a group holding skills.
skills=()
while IFS= read -r file; do
  name="$(basename "$(dirname "$file")")"
  skills+=("$name")
  [[ "$(head -1 "$file")" = "---" ]] || problem "$name: SKILL.md does not start with front matter"
  awk 'NR>1 && /^---$/ {found=1; exit} END {exit !found}' "$file" || problem "$name: front matter has no closing ---"
  front="$(awk 'NR==1{next} /^---$/{exit} {print}' "$file")"
  grep -qx "name: $name" <<<"$front" || problem "$name: front matter name is not '$name'"
  grep -qE '^description: .+' <<<"$front" || problem "$name: front matter has no description"
  # Claude Code reads these, but a strict YAML parser (skills.sh, other agents) stops at ': ' or ' #' in a plain value.
  if grep -qE '^description: .*(: | #)' <<<"$front"; then problem "$name: description contains ': ' or ' #', which is not valid YAML; reword it"; fi
done < <(find skills -name SKILL.md | sort)
dupes="$(printf '%s\n' "${skills[@]}" | sort | uniq -d)"
[[ -z "$dupes" ]] || problem "skill names must be unique across groups: $dupes"

# README's skill table lists exactly the skills, and every link in it resolves.
listed="$(grep -oE '^\| \[[a-z0-9-]+\]\(skills/' README.md | sed -E 's/^\| \[([a-z0-9-]+)\].*/\1/' | sort)"
actual="$(printf '%s\n' "${skills[@]}" | sort)"
if [[ "$listed" != "$actual" ]]; then
  problem "README skill table does not match the skills:"
  diff <(echo "$listed") <(echo "$actual") | sed 's/^/  /' || true
fi
while IFS= read -r path; do
  [[ -f "$path" ]] || problem "README links to a missing file: $path"
done < <(grep -oE 'skills/[a-z0-9/-]+/SKILL\.md' README.md | sort -u)

# Settings are valid JSON, and the public file carries no machine-specific paths.
for settings in claude/settings.json claude/profiles/*.json; do
  python3 -m json.tool "$settings" >/dev/null || problem "$settings is not valid JSON"
  if grep -q '/Users/' "$settings"; then problem "$settings contains a /Users/ path; use \$HOME"; fi
done

# terminal-aliases, when it is cloned beside this repo: the paths its aliases call exist here, and an alias
# that runs apply or destroy is denied like the command itself, because Claude's shell loads the aliases.
aliases="../terminal-aliases/aliases"
if [[ -f "$aliases" ]]; then
  while IFS= read -r path; do
    [[ -e "$path" ]] || problem "terminal-aliases calls a missing file: $path"
  done < <(sed -nE 's|^alias .*/claude-harness/([^" ]+).*|\1|p' "$aliases")
  while IFS= read -r path; do
    # A skill with its own repo is looked up in that clone, and skipped when it is not there.
    own="../${path%%/*}"
    if grep -qF "/${path%%/*}\"" scripts/update/update.sh && [[ ! -d "$own" ]]; then continue; fi
    [[ -n "$(find skills "$own/skills" -path "*/$path" 2>/dev/null)" ]] || problem "terminal-aliases calls a missing skill file: $path"
  done < <(sed -nE 's|^alias .*/\.claude/skills/([^" ]+).*|\1|p' "$aliases")
  while IFS= read -r name; do
    grep -qF "\"Bash($name:*)\"" claude/settings.json || problem "the alias $name runs apply or destroy, and claude/settings.json does not deny it"
  done < <(sed -nE 's/^alias ([a-z]+)="(terraform|terragrunt) (apply|destroy).*/\1/p' "$aliases")
else
  echo "note: terminal-aliases is not beside this repo, its aliases are not checked"
fi

# Every shell script parses, and passes the linter where it is installed (it is in CI).
# Keep this comment free of the linter's own name at the start: it reads such lines as directives.
scripts_sh=()
while IFS= read -r f; do scripts_sh+=("$f"); done < <(find scripts skills -name '*.sh' | sort)
for script in ${scripts_sh[@]+"${scripts_sh[@]}"}; do bash -n "$script" || problem "$script: syntax error"; done
while IFS= read -r py; do python3 -m py_compile "$py" || problem "$py: syntax error"; done < <(find scripts skills -name '*.py' | sort)
while IFS= read -r mjs; do node --check "$mjs" || problem "$mjs: syntax error"; done < <(find skills -name '*.mjs' | sort)
# Python tests (test_*.py) of skills and scripts run from their own folder.
while IFS= read -r t; do
  if ! out="$(cd "$(dirname "$t")" && python3 -m unittest -q "$(basename "$t" .py)" 2>&1)"; then
    problem "$t: tests failed"
    echo "$out" | tail -40
  fi
done < <(find skills scripts -name 'test_*.py' | sort)
if command -v shellcheck >/dev/null; then
  shellcheck "${scripts_sh[@]}" || problem "shellcheck found issues"
else
  echo "note: shellcheck not installed, skipped"
fi

# Skills, docs and scripts are English only: fail on any letter outside ASCII (accented or
# language-specific letters). Typographic punctuation and symbols are fine.
# Python, not grep -P: BSD grep on macOS has no -P, and a silent failure would pass everything.
python3 -I - <<'PY' || problem "non-English text above (skills, docs and scripts are English only)"
import sys
import unicodedata
from pathlib import Path

roots = ["skills", "README.md", "CLAUDE.md", "TOKEN-EFFICIENCY.md", "claude", "scripts", ".github"]
skip_dirs = {"node_modules", ".git", "__pycache__"}
hits = []
for root in roots:
    p = Path(root)
    for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
        if not f.is_file() or skip_dirs & set(f.parts):
            continue
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable
        for n, line in enumerate(lines, 1):
            if any(ord(c) > 127 and unicodedata.category(c).startswith("L") for c in line):
                hits.append(f"  {f}:{n}: {line.strip()[:100]}")
for h in hits[:10]:
    print(h)
sys.exit(1 if hits else 0)
PY

if [[ "$fail" = 0 ]]; then echo "all checks passed"; fi
exit "$fail"
