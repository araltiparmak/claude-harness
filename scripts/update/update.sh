#!/usr/bin/env bash
set -euo pipefail

# Pulls this repo and the skill repos beside it, then installs the Claude Code setup into ~/.claude.
# The README describes each part.
# Rules the code below relies on:
# - Only links into these repos are made, changed or removed; any other skill is left alone.
# - SKIP_SKILLS names skills or groups this machine does not use ("dev slides"); they are
#   not linked, and their old links are removed.
# - HARNESS_PROFILE names the file in claude/profiles that this machine puts on top of the settings ("work", "home").

MINE="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$HOME/.claude/skills"
# A skill with a repo of its own is cloned beside this repo and linked from there.
REPOS=("$MINE" "$(dirname "$MINE")/diagram" "$(dirname "$MINE")/trailer" "$(dirname "$MINE")/worklog")

# skipped <group/name>: true, and says so, when SKIP_SKILLS names the skill or one of its groups.
skipped() {
  local skill="$1" word
  for word in ${SKIP_SKILLS:-}; do
    [[ "/$skill/" == *"/$word/"* ]] && { echo "skipped $skill (SKIP_SKILLS)"; return 0; }
  done
  return 1
}

# ours <path>: true when it is a link into the skills of one of the repos.
ours() {
  local path="$1" repo
  [[ -L "$path" ]] || return 1
  for repo in "${REPOS[@]}"; do
    [[ "$(readlink "$path")" == "$repo"/skills/* ]] && return 0
  done
  return 1
}

# get <repo folder>: pulls the repo, or clones it when the folder is missing.
get() {
  local repo="$1"
  if [[ -d "$repo" ]]; then
    echo "== pull $repo"
    git -C "$repo" pull --ff-only --quiet </dev/null || echo "warn: could not fast-forward $repo; installing what is there" >&2
  else
    echo "== clone $repo"
    git clone --quiet "https://github.com/araltiparmak/$(basename "$repo").git" "$repo" </dev/null \
      || echo "warn: could not clone $repo; its skills are not installed" >&2
  fi
}

# Bash reads a script while it runs. main is read whole before it starts, so the pull below
# can rewrite this file without changing the run in progress.
main() {
  for repo in "${REPOS[@]}"; do get "$repo"; done

  echo "== settings"
  local profile="${HARNESS_PROFILE:+$MINE/claude/profiles/$HARNESS_PROFILE.json}"
  if [[ -n "$profile" && ! -f "$profile" ]]; then
    echo "warn: settings.json not updated: no profile $profile (HARNESS_PROFILE)" >&2
  else
    python3 "$MINE/scripts/update/build-settings.py" "$MINE/claude/settings.json" \
      "$HOME/.claude/settings.json" "$HOME/.claude/.harness/settings.last.json" ${profile:+"$profile"} \
      || echo "warn: settings.json not updated (see above)" >&2
  fi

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
  for repo in "${REPOS[@]}"; do
    [[ -d "$repo/skills" ]] || continue
    while IFS= read -r file; do
      src="$(dirname "$file")"
      name="$(basename "$src")"
      skipped "${src#"$repo"/skills/}" && continue
      if [[ -e "$DEST/$name" || -L "$DEST/$name" ]] && ! ours "$DEST/$name"; then
        echo "skip $name: $DEST/$name is not from $repo" >&2
        continue
      fi
      names+="$name "
      ln -sfn "$src" "$DEST/$name"
      echo "linked  $name"
    done < <(find "$repo/skills" -name SKILL.md | sort)
  done

  # Remove links into these repos whose skill is gone or skipped.
  for entry in "$DEST"/*; do
    ours "$entry" && [[ "$names" != *" $(basename "$entry") "* ]] || continue
    rm "$entry"
    echo "removed $(basename "$entry")"
  done
}

main
