#!/bin/sh
# Compare the pages with their proofs: all of them, or given a git ref, only
# those that belong to the parts changed since it.
set -eu
cd "$(dirname "$0")"
[ $# -eq 0 ] && exec tools/pressproof

base=$(git merge-base "$1" HEAD)
parts=$({ git diff --name-only "$base"; git ls-files --others --exclude-standard; } |
  sed -n 's|^grid/\([a-z]*\)\.py$|\1|p; s|^p[a-z]*/\([a-z]*\)-.*\.txt$|\1|p' | sort -u)
names=$(for part in $parts; do
  for page in puzzles/"$part"-*.txt; do
    [ ! -f "$page" ] || basename "$page" .txt
  done
done)
if [ -z "$names" ]; then
  echo "no page belongs to what changed since $1"
  exit 0
fi
exec tools/pressproof $names
