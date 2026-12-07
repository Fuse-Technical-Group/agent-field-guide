#!/bin/sh
# Add or update the Agent Field Guide in this repo. Run from the repo root:
#
#     sh sync.sh [AGENTS.md]
#
# If AGENTS.md is missing, installs the starter. If it exists, replaces the
# block between the agent-field-guide markers, or appends the block when
# there is none. Text outside the markers is never touched. Also adds
# CLAUDE.md, which imports AGENTS.md, when the repo has none.
#
# Needs only git. Fetches the guide's main branch anonymously over HTTPS and
# reads the published files under dist/agents-md/.
# Set AFG_REMOTE to fetch from another URL or path. Set AFG_SOURCE to a
# directory to read the files from it instead of fetching; the guide's own
# repo regenerates its AGENTS.md with AFG_SOURCE=src/agents-md.
set -eu

remote=${AFG_REMOTE:-https://github.com/Fuse-Technical-Group/agent-field-guide.git}
file=${1:-AGENTS.md}
start='<!-- agent-field-guide:start'
end='<!-- agent-field-guide:end -->'

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# Print dist/agents-md/$1 from main, or $1 from AFG_SOURCE when set.
fetch() {
  if [ -n "${AFG_SOURCE:-}" ]; then
    cat "$AFG_SOURCE/$1"
    return
  fi
  if [ ! -d "$tmp/repo" ]; then
    git init -q --bare "$tmp/repo"
    git -C "$tmp/repo" fetch -q --depth 1 "$remote" main
  fi
  git -C "$tmp/repo" show "FETCH_HEAD:dist/agents-md/$1"
}

if [ ! -f CLAUDE.md ]; then
  fetch CLAUDE.md > "$tmp/CLAUDE.md"
  cp "$tmp/CLAUDE.md" CLAUDE.md
  echo "added CLAUDE.md"
elif ! grep -q '@AGENTS.md' CLAUDE.md; then
  echo "note: CLAUDE.md doesn't import AGENTS.md; add a line '@AGENTS.md' so Claude Code reads the guide"
fi

if [ ! -f "$file" ]; then
  fetch AGENTS.md > "$tmp/new"
  cp "$tmp/new" "$file"
  echo "added $file"
  exit 0
fi

fetch field-guide.md > "$tmp/guide"
version=$(git hash-object "$tmp/guide")
{
  printf '%s version=%s -->\n\n' "$start" "$version"
  cat "$tmp/guide"
  printf '\n%s\n' "$end"
} > "$tmp/block"

starts=$(grep -c "^$start " "$file" || true)
ends=$(grep -c "^$end" "$file" || true)

if [ "$starts" -eq 0 ] && [ "$ends" -eq 0 ]; then
  { cat "$file"; printf '\n'; cat "$tmp/block"; } > "$tmp/new"
  cp "$tmp/new" "$file"
  echo "appended the field guide to $file"
  exit 0
fi

if [ "$starts" -ne 1 ] || [ "$ends" -ne 1 ]; then
  echo "$file has $starts start and $ends end markers; expected one of each. Fix it by hand." >&2
  exit 1
fi

if grep -q "^$start version=$version -->" "$file"; then
  echo "$file already has the latest field guide"
  exit 0
fi

awk -v block="$tmp/block" -v start="$start " -v end="$end" '
  index($0, start) == 1 { while ((getline line < block) > 0) print line; skip = 1; next }
  skip && index($0, end) == 1 { skip = 0; next }
  !skip { print }
  END { if (skip) exit 1 }
' "$file" > "$tmp/new" || {
  echo "$file: the end marker comes before the start marker. Fix it by hand." >&2
  exit 1
}
cp "$tmp/new" "$file"
echo "updated the field guide in $file to $version"
