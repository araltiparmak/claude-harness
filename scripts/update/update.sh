#!/usr/bin/env bash
set -euo pipefail

# Pulls this repo, then installs its Claude Code setup into ~/.claude. The README describes each part.
# Rules the code below relies on:
# - Only links into this repo are made, changed or removed; any other skill is left alone.
# - SKIP_SKILLS names skills or groups this machine does not use ("dev slides"); they are
#   not linked, and their old links are removed.

MINE="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$HOME/.claude/skills"

# skipped <group/name>: true, and says so, when SKIP_SKILLS names the skill or one of its groups.
skipped() {
  local skill="$1" word
  for word in ${SKIP_SKILLS:-}; do
    [[ "/$skill/" == *"/$word/"* ]] && { echo "skipped $skill (SKIP_SKILLS)"; return 0; }
  done
  return 1
}

# ours <path>: true when it is a link into this repo's skills.
ours() {
  local path="$1"
  [[ -L "$path" && "$(readlink "$path")" == "$MINE"/skills/* ]]
}

# Bash reads a script while it runs. main is read whole before it starts, so the pull below
# can rewrite this file without changing the run in progress.
main() {
  echo "== pull $MINE"
  git -C "$MINE" pull --ff-only --quiet </dev/null || echo "warn: could not fast-forward $MINE; installing what is there" >&2

  echo "== settings"
  python3 "$MINE/scripts/update/build-settings.py" "$MINE/claude/settings.json" \
    "$HOME/.claude/settings.json" "$HOME/.claude/.harness/settings.last.json" \
    || echo "warn: settings.json not updated (see above)" >&2

  if [[ -L "$HOME/.claude/CLAUDE.md" || ! -e "$HOME/.claude/CLAUDE.md" ]] \
    || cmp -s "$HOME/.claude/CLAUDE.md" "$MINE/claude/CLAUDE.md"; then
    ln -sfn "$MINE/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
    echo "linked CLAUDE.md"
  else
    echo "skip CLAUDE.md: ~/.claude/CLAUDE.md differs from claude/CLAUDE.md; merge them, then delete the live file" >&2
  fi

  echo "== link skills"
  mkdir -p "$DEST"
  names=" "
  # A folder with SKILL.md is a skill, at any depth; a folder without one is a group.
  while IFS= read -r file; do
    src="$(dirname "$file")"
    name="$(basename "$src")"
    skipped "${src#"$MINE"/skills/}" && continue
    if [[ -e "$DEST/$name" || -L "$DEST/$name" ]] && ! ours "$DEST/$name"; then
      echo "skip $name: $DEST/$name is not from this repo" >&2
      continue
    fi
    names+="$name "
    ln -sfn "$src" "$DEST/$name"
    echo "linked  $name"
  done < <(find "$MINE/skills" -name SKILL.md | sort)

  # Remove this repo's links whose skill is gone or skipped.
  for entry in "$DEST"/*; do
    ours "$entry" && [[ "$names" != *" $(basename "$entry") "* ]] || continue
    rm "$entry"
    echo "removed $(basename "$entry")"
  done
}

main
