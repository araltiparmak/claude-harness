#!/usr/bin/env bash
set -euo pipefail

# Pulls this repo and the skill repos beside it, then installs the Claude Code setup into ~/.claude.
# The README describes each part.
# Rules the code below relies on:
# - Only links into these repos are made, changed or removed; any other skill is left alone.
# - The profile of this machine ("home", "work") is asked for once and saved in ~/.claude/.harness/profile.
#   `update.sh work` changes it. claude/profiles/<profile>.json goes on top of the settings.
# - claude/profiles/<profile>.skip-skills and SKIP_SKILLS name skills or groups this machine does not
#   use ("dev slides"); they are not linked, and their old links are removed.

MINE="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$HOME/.claude/skills"
PROFILES="$MINE/claude/profiles"
SAVED="$HOME/.claude/.harness/profile"
# A skill with a repo of its own is cloned beside this repo and linked from there.
REPOS=("$MINE" "$(dirname "$MINE")/diagram" "$(dirname "$MINE")/trailer" "$(dirname "$MINE")/worklog")

# choose_profile [name]: sets PROFILE from the argument, the saved answer, HARNESS_PROFILE or a question,
# in that order, and saves it. PROFILE stays empty when there is nobody to ask.
choose_profile() {
  local file names="" answer="${1:-}"
  PROFILE=""
  for file in "$PROFILES"/*.json; do names+="${names:+/}$(basename "$file" .json)"; done
  if [[ -n "$answer" ]]; then
    [[ "/$names/" == *"/$answer/"* ]] || { echo "error: no profile '$answer'; choose one of: $names" >&2; exit 1; }
  else
    [[ -f "$SAVED" ]] && answer="$(cat "$SAVED")"
    [[ -n "$answer" && "/$names/" == *"/$answer/"* ]] || answer="${HARNESS_PROFILE:-}"
    while [[ -z "$answer" || "/$names/" != *"/$answer/"* ]]; do
      if [[ ! -t 0 ]]; then
        echo "warn: no profile chosen for this machine; run update.sh in a terminal, or name one: $names" >&2
        return 0
      fi
      read -rp "Which profile is this machine? ($names) " answer || { echo; return 0; }
    done
  fi
  PROFILE="$answer"
  mkdir -p "$(dirname "$SAVED")"
  echo "$PROFILE" > "$SAVED"
  echo "== profile $PROFILE (change it with: update.sh <$names>)"
}

# skipped <group/name>: true, and says so, when SKIP names the skill or one of its groups.
skipped() {
  local skill="$1" word
  for word in $SKIP; do
    [[ "/$skill/" == *"/$word/"* ]] && { echo "skipped $skill (not used on this machine)"; return 0; }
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
  choose_profile "$@"
  for repo in "${REPOS[@]}"; do get "$repo"; done

  echo "== settings"
  python3 "$MINE/scripts/update/build-settings.py" "$MINE/claude/settings.json" \
    "$HOME/.claude/settings.json" "$HOME/.claude/.harness/settings.last.json" ${PROFILE:+"$PROFILES/$PROFILE.json"} \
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
  SKIP="${SKIP_SKILLS:-}"
  if [[ -n "$PROFILE" && -f "$PROFILES/$PROFILE.skip-skills" ]]; then SKIP+=" $(cat "$PROFILES/$PROFILE.skip-skills")"; fi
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

main "$@"
