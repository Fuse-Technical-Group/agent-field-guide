#!/bin/sh
# Tests for tools/governance-lint.sh. Each case builds a small fixture tree in
# a temporary directory, runs the lint there, and checks the exit code and the
# file:line it reports. Run from anywhere: sh tools/governance-lint.test.sh
# Set AWK=mawk to run the lint with another awk, SH=dash with another shell.

set -u

here=$(cd "$(dirname "$0")" && pwd)
lint="$here/governance-lint.sh"
tmp_root=$(mktemp -d)
trap 'rm -rf "$tmp_root"' EXIT

passed=0
failed=0
case_dir=
out=
status=0

# Start a fixture with a valid REQUIREMENTS.md, SPEC.md and README.md, and no
# CHANGELOG.md. The README is compact so its reference stays on line 5.
fixture() {
  case_dir="$tmp_root/case$((passed + failed))"
  mkdir -p "$case_dir"
  cat >"$case_dir/REQUIREMENTS.md" <<'EOF'
# Example — requirements

## Problem statement §req:problem-statement

The thing is slow.

## Constraints §req:constraints

Deployment status: never shipped.
EOF
  cat >"$case_dir/SPEC.md" <<'EOF'
# Example — spec

## Fast thing §spec:fast-thing

*Status: not started*

Make it fast (§req:problem-statement).

### Detail §spec:fast-thing-detail

See §spec:fast-thing and §req:constraints.

## Other thing §spec:other-thing

*Status: complete*

Builds on §spec:fast-thing-detail.
EOF
  cat >"$case_dir/README.md" <<'EOF'
# Example
## Installation
## Usage
## License
See §spec:fast-thing.
EOF
}

run_lint() {
  out=$(cd "$case_dir" && ${SH:-sh} "$lint" 2>&1)
  status=$?
}

pass() { passed=$((passed + 1)); }
fail() {
  failed=$((failed + 1))
  printf 'FAIL: %s\n%s\n---\n' "$1" "$out"
}

expect_ok() {
  run_lint
  if [ "$status" -eq 0 ]; then pass; else fail "$1 (expected exit 0, got $status)"; fi
}

# expect_error NAME FILE:LINE — non-zero exit and FILE:LINE in the output.
expect_error() {
  run_lint
  if [ "$status" -eq 0 ]; then
    fail "$1 (expected non-zero exit)"
  elif ! printf '%s\n' "$out" | grep -q "^$2: "; then
    fail "$1 (expected a message at $2)"
  else
    pass
  fi
}

# Replace line N of a fixture file with TEXT (an empty TEXT deletes the line).
set_line() {
  awk -v n="$2" -v text="$3" 'NR == n { if (text != "") print text; next } { print }' \
    "$case_dir/$1" >"$case_dir/$1.tmp" && mv "$case_dir/$1.tmp" "$case_dir/$1"
}

append() { printf '%s\n' "$2" >>"$case_dir/$1"; }

fixture
expect_ok "valid governance files pass"

fixture
set_line SPEC.md 5 ""
expect_error "missing status line" "SPEC.md:3"

fixture
set_line SPEC.md 5 "*Status: done*"
expect_error "unknown status value" "SPEC.md:3"

fixture
set_line SPEC.md 5 "Make it fast."
expect_error "prose before the status line" "SPEC.md:3"

fixture
set_line SPEC.md 4 "
"
expect_ok "blank lines between heading and status line"

fixture
append SPEC.md "
Also see §spec:nope."
expect_error "dangling reference in SPEC.md" "SPEC.md:19"

fixture
append README.md "Or §req:missing."
expect_error "dangling reference in README.md" "README.md:6"

fixture
append SPEC.md "
## Fast again §spec:fast-thing

*Status: not started*"
expect_error "duplicate slug" "SPEC.md:19"

fixture
append SPEC.md "
## Fast again §spec:fast-thing

*Status: not started*"
run_lint
if printf '%s\n' "$out" | grep -qx 'README.md:5: ambiguous reference §spec:fast-thing: defined at SPEC.md:3, SPEC.md:19' &&
  printf '%s\n' "$out" | grep -qx 'SPEC.md:19: duplicate slug §spec:fast-thing (also defined at SPEC.md:3)'; then
  pass
else
  fail "duplicate and ambiguous messages list every definition"
fi

fixture
set_line REQUIREMENTS.md 7 "## Constraints"
expect_error "## heading without a slug" "REQUIREMENTS.md:7"

fixture
set_line REQUIREMENTS.md 7 "## Constraints §spec:constraints"
expect_error "slug prefix does not match the file" "REQUIREMENTS.md:7"

fixture
set_line REQUIREMENTS.md 7 "## Constraints §req:Constraints_1"
expect_error "malformed slug" "REQUIREMENTS.md:7"

fixture
set_line SPEC.md 13 "## 8. Other thing §spec:other-thing"
expect_error "numeric ordinal heading" "SPEC.md:13"

fixture
set_line SPEC.md 13 "## 3D visualization §spec:other-thing"
expect_ok "heading starting with a digit but no ordinal"

fixture
append SPEC.md "
See §8.9 for details."
expect_error "numeric reference" "SPEC.md:19"

fixture
# shellcheck disable=SC2016 # literal Markdown
append SPEC.md '
Write `§spec:offline-sync` to cross-reference, or ``§spec:x``.

```markdown
## Not a heading
See §spec:example.
```

~~~
## 1. Also not a heading
~~~'
expect_ok "inline code spans and fenced blocks are ignored"

fixture
# shellcheck disable=SC2016 # literal Markdown
append SPEC.md '
```inline``` is a code span, not a fence.

See §spec:nope.'
expect_error "a line starting with an inline triple-backtick span opens no fence" "SPEC.md:21"

fixture
set_line README.md 4 "## Licence"
expect_error "README without a License heading" "README.md:1"
if ! printf '%s\n' "$out" | grep -q 'README.md:1: .*## License'; then
  fail "the README message names the missing heading"
fi

fixture
set_line README.md 3 ""
expect_error "README without a Usage heading" "README.md:1"

fixture
set_line README.md 2 "## Getting Started"
expect_ok "Getting started instead of Installation, any case"

fixture
set_line README.md 4 "### License"
expect_error "README License heading at the wrong level" "README.md:1"

fixture
# shellcheck disable=SC2016 # literal Markdown
set_line README.md 4 '```
## License
```'
expect_error "a heading inside a fenced block does not count" "README.md:1"

fixture
rm "$case_dir/README.md"
expect_error "missing README.md" "README.md:1"

fixture
: >"$case_dir/README.md"
expect_error "empty README.md" "README.md:1"

fixture
mkdir -p "$case_dir/docs"
printf '# Docs\n\nNotes.\n' >"$case_dir/docs/README.md"
expect_ok "only the root README needs the headings"

fixture
printf '# Changelog\n\n## [Unreleased]\n\nSee §spec:gone.\n' >"$case_dir/CHANGELOG.md"
expect_ok "CHANGELOG with an Unreleased heading; its references are not checked"

fixture
printf '# Changelog\n\n## [1.0.0] - 2026-01-01\n' >"$case_dir/CHANGELOG.md"
expect_error "CHANGELOG without an Unreleased heading" "CHANGELOG.md:1"

fixture
: >"$case_dir/CHANGELOG.md"
expect_error "empty CHANGELOG.md" "CHANGELOG.md:1"

fixture
printf '# Changelog\n\n## [1.0.0] - 2026-01-01\n' >"$case_dir/CHANGELOG.md"
printf '{}\n' >"$case_dir/release-please-config.json"
expect_ok "release-please writes the CHANGELOG: its check is skipped"
if ! printf '%s\n' "$out" | grep -q 'release-please-config.json found; skipping'; then
  fail "the skip names the release tool config"
fi

fixture
printf '# Changelog\n\n## 1.0.0\n' >"$case_dir/CHANGELOG.md"
printf '{}\n' >"$case_dir/.releaserc.json"
expect_ok "semantic-release writes the CHANGELOG: its check is skipped"

fixture
mkdir -p "$case_dir/pkg"
printf '# Changelog\n\n## [1.0.0]\n' >"$case_dir/pkg/CHANGELOG.md"
expect_ok "only the root CHANGELOG needs the Unreleased heading"

fixture
rm "$case_dir/REQUIREMENTS.md" "$case_dir/SPEC.md" "$case_dir/README.md"
expect_error "README is checked even with no other governance files" "README.md:1"

fixture
(cd "$case_dir" && git init -q . && printf 'dist/\n' >.gitignore)
mkdir -p "$case_dir/dist"
printf '# Built\n\n## Broken\n\nSee §spec:nope.\n' >"$case_dir/dist/SPEC.md"
expect_ok "gitignored governance files are skipped"
mkdir -p "$case_dir/docs"
printf '# Docs\n\n## Broken\n' >"$case_dir/docs/SPEC.md"
expect_error "untracked governance files are linted" "docs/SPEC.md:3"

printf '%d passed, %d failed\n' "$passed" "$failed"
[ "$failed" -eq 0 ]
