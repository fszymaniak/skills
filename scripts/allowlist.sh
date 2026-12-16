#!/usr/bin/env bash
# Regenerate allow.tsv from the current scan hits of every skill.
# Run ONLY after you have read and triaged every hit: this silences them until
# the file changes (entries are pinned to each file's sha256).
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SCAN="$REPO/skills/security/skill-audit/scripts/scan.sh"
out="$REPO/allow.tsv"; : > "$out.tmp"
while IFS= read -r -d '' md; do
  d="$(dirname "$md")"
  bash "$SCAN" "$d" 2>/dev/null | awk -F'\t' 'NF>=3 {split($3,a,":"); print $2"\t"a[1]}' | sort -u |
  while IFS=$'\t' read -r cat rel; do
    printf '%s\t%s\t%s\n' "$cat" "$rel" "$(sha256sum "$d/$rel" | cut -d' ' -f1)"
  done >> "$out.tmp"
done < <(find "$REPO/skills" -name SKILL.md -print0)
sort -u "$out.tmp" > "$out"; rm -f "$out.tmp"
echo "wrote $(wc -l < "$out") entries to allow.tsv"
