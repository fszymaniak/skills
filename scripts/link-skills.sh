#!/usr/bin/env bash
# Dev only: symlink every skill into ~/.claude/skills so `git pull` updates them.
# Do not use together with the plugin install (you would get every skill twice).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/.claude/skills}"
mkdir -p "$DEST"
while IFS= read -r -d '' md; do
  src="$(dirname "$md")"; name="$(basename "$src")"
  if [ -e "$DEST/$name" ] && [ ! -L "$DEST/$name" ]; then
    echo "skip $name: $DEST/$name exists and is not a symlink" >&2; continue
  fi
  ln -sfn "$src" "$DEST/$name" && echo "linked $name"
done < <(find "$REPO/skills" -name SKILL.md -print0)
