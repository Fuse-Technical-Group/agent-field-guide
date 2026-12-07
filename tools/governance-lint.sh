#!/bin/sh
# Governance lint: checks REQUIREMENTS.md, SPEC.md, ROADMAP.md, README.md and
# CHANGELOG.md.
#
#   sh tools/governance-lint.sh
#
# Checks, in order:
#   1. Markdown lint, with markdownlint-cli2 if it is installed.
#   2. Every "## " heading in a SPEC.md is followed by a *Status:* line.
#   3. Slug definitions: every "## " heading ends with its file's slug
#      (REQUIREMENTS.md §req:, SPEC.md §spec:, ROADMAP.md §road:), no heading
#      starts with a numeric ordinal, and no slug is defined twice.
#   4. Slug references: every §req:/§spec:/§road: reference resolves to exactly
#      one definition, and no reference is numeric (§8.9).
#   5. The root README.md exists and has "## " Installation (or Getting started),
#      Usage and License headings, in any case.
#   6. A root CHANGELOG.md, if present, has an "## [Unreleased]" heading. It
#      gets no slug or reference checks. Skipped, with a note, when a release
#      tool's config file is at the root (release-please, semantic-release):
#      those tools write CHANGELOG.md without an Unreleased section.
#   7. Vale, if .vale.ini exists and vale is installed.
#
# Each violation prints as file:line: message. Exits non-zero on any error.
# Installs nothing. Set AWK to choose the awk implementation.

set -u
LC_ALL=C
export LC_ALL

awk_cmd=${AWK:-awk}
root=$(git rev-parse --show-toplevel 2>/dev/null) || root=$(pwd)
cd "$root" || exit 2

errors=0

# Print governance files named $@ at any depth, one per line, relative to the
# repo root. Inside git: tracked and untracked files, minus .gitignore matches.
list_files() {
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    for name in "$@"; do
      set -- "$@" "$name" "**/$name"
      shift
    done
    git ls-files --cached --others --exclude-standard -- "$@" | sort -u
  else
    for name in "$@"; do
      find . \( -name .git -o -name node_modules \) -prune -o -type f -name "$name" -print
    done | sed 's|^\./||' | sort -u
  fi
}

# 1. Markdown lint
if ! command -v markdownlint-cli2 >/dev/null 2>&1; then
  echo "note: markdownlint-cli2 not found; skipping Markdown lint (CI runs it)"
elif [ ! -f .markdownlint.json ]; then
  echo "note: no .markdownlint.json; skipping Markdown lint"
elif ! markdownlint-cli2 "**/REQUIREMENTS.md" "**/SPEC.md" "**/README.md"; then
  errors=$((errors + 1))
fi

# 5-6. A missing or empty README, or an empty CHANGELOG (awk sees no lines in
# an empty file). Their headings are checked with the other files below.
if [ ! -s README.md ]; then
  echo "README.md:1: README.md is missing or empty; it needs Installation (or Getting started), Usage and License headings" >&2
  errors=$((errors + 1))
fi
release_config=
for f in release-please-config.json .release-please-manifest.json \
  .releaserc .releaserc.json .releaserc.yaml .releaserc.yml \
  .releaserc.js .releaserc.cjs .releaserc.mjs \
  release.config.js release.config.cjs release.config.mjs; do
  if [ -f "$f" ]; then
    release_config=$f
    break
  fi
done
changelog=
if [ -f CHANGELOG.md ] && [ -n "$release_config" ]; then
  echo "note: $release_config found; skipping the CHANGELOG.md heading check (a release tool writes it)"
elif [ -s CHANGELOG.md ]; then
  changelog=CHANGELOG.md
elif [ -f CHANGELOG.md ]; then
  echo 'CHANGELOG.md:1: missing the "## [Unreleased]" heading' >&2
  errors=$((errors + 1))
fi

# 2-6. Status lines, slugs, README and CHANGELOG headings
files=$(list_files REQUIREMENTS.md SPEC.md ROADMAP.md README.md)
if [ -n "$files$changelog" ]; then
  old_ifs=$IFS
  IFS='
'
  set -f
  # shellcheck disable=SC2086 # split on newlines only
  set -- $files
  set +f
  IFS=$old_ifs

  # Pass 1 checks headings and status lines and collects slug definitions.
  # Pass 2 checks references against those definitions. The root CHANGELOG.md
  # goes through pass 1 only, for its heading check.
  # shellcheck disable=SC2016 # awk program, not shell
  awk_program='
function role(path,   b) {
  b = path
  sub(/.*\//, "", b)
  if (b == "REQUIREMENTS.md") return "req"
  if (b == "SPEC.md") return "spec"
  if (b == "ROADMAP.md") return "road"
  return ""
}
function err(file, line, msg) {
  printf "%s:%d: %s\n", file, line, msg
  nerr++
}
# Reports the headings the root README.md or CHANGELOG.md just read lacks.
function flush_doc() {
  if (doc == "readme") {
    if (!seen_install) err("README.md", 1, "missing a \"## Installation\" or \"## Getting started\" heading")
    if (!seen_usage) err("README.md", 1, "missing a \"## Usage\" heading")
    if (!seen_license) err("README.md", 1, "missing a \"## License\" heading")
  } else if (doc == "changelog" && !seen_unreleased) {
    err("CHANGELOG.md", 1, "missing the \"## [Unreleased]\" heading")
  }
  doc = ""
  seen_install = seen_usage = seen_license = seen_unreleased = 0
}
function flush_status() {
  if (status_line) err(status_file, status_line, "heading must be followed by *Status: not started*, *Status: in progress* or *Status: complete*")
  status_line = 0
}
# Returns 1 when the line opens, closes or sits inside a fenced code block.
function in_fence(line,   t, c, n) {
  t = line
  sub(/^ +/, "", t)
  c = substr(t, 1, 1)
  if (fence == "") {
    if (t ~ /^```/ || t ~ /^~~~/) {
      match(t, c == "`" ? "^`+" : "^~+")
      # A backtick in the rest of the line makes it a code span, not a fence.
      if (c == "`" && index(substr(t, RLENGTH + 1), "`")) return 0
      fence = c
      fence_len = RLENGTH
      return 1
    }
    return 0
  }
  if (c == fence) {
    match(t, c == "`" ? "^`+" : "^~+")
    if (RLENGTH >= fence_len && substr(t, RLENGTH + 1) ~ /^[ \t]*$/) fence = ""
  }
  return 1
}
# Sets tok to the heading text s trailing §token ("" if none) and returns
# the heading text without it.
function split_slug(s,   head) {
  tok = ""
  sub(/[ \t]+$/, "", s)
  if (match(s, S "[^ \t]*$")) {
    tok = substr(s, RSTART + length(S))
    head = substr(s, 1, RSTART - 1)
    sub(/[ \t]+$/, "", head)
    return head
  }
  return s
}
FNR == 1 {
  if (pass == 1) flush_status()
  flush_doc()
  if (pass == 1 && FILENAME == "README.md") doc = "readme"
  if (pass == 1 && FILENAME == "CHANGELOG.md") doc = "changelog"
  fence = ""
  r = role(FILENAME)
}
pass == 1 {
  if (status_line && $0 !~ /^[ \t]*$/) {
    if ($0 !~ /^\*Status: (not started|in progress|complete)\*$/) flush_status()
    status_line = 0
  }
  if (in_fence($0)) next
  if (doc != "" && $0 ~ /^##[ \t]/) {
    h = substr($0, 3)
    sub(/^[ \t]+/, "", h)
    sub(/[ \t]+$/, "", h)
    if (doc == "changelog") {
      if (h == "[Unreleased]") seen_unreleased = 1
    } else {
      h = tolower(h)
      if (h == "installation" || h == "getting started") seen_install = 1
      if (h == "usage") seen_usage = 1
      if (h == "license") seen_license = 1
    }
  }
  if (r == "" || $0 !~ /^#+([ \t]|$)/) next
  level = match($0, /^#+/) ? RLENGTH : 0
  text = substr($0, level + 1)
  sub(/^[ \t]+/, "", text)
  head = split_slug(text)
  if (level >= 2 && head ~ /^[0-9]+(([.][0-9]+)+[.)]?|[.)])( |$)/)
    err(FILENAME, FNR, "heading starts with a numeric ordinal; drop the number")
  if (r == "spec" && level == 2) { status_file = FILENAME; status_line = FNR }
  if (tok == "") {
    if (level == 2) err(FILENAME, FNR, "## heading must end with a " S r ": slug")
    next
  }
  p = tok
  sub(/:.*/, "", p)
  slug = substr(tok, length(p) + 2)
  if (index(tok, ":") == 0 || p != r) {
    err(FILENAME, FNR, "heading slug " S tok " must use this file prefix " S r ":")
    next
  }
  if (slug !~ /^[a-z0-9]+(-[a-z0-9]+)*$/) {
    err(FILENAME, FNR, "malformed slug " S tok " (use lowercase letters, digits and hyphens)")
    next
  }
  if (tok in def) err(FILENAME, FNR, "duplicate slug " S tok " (also defined at " loc[tok] ")")
  def[tok]++
  loc[tok] = def[tok] > 1 ? loc[tok] ", " FILENAME ":" FNR : FILENAME ":" FNR
  next
}
pass == 2 {
  if (in_fence($0)) next
  line = $0
  if (line ~ /^#+([ \t]|$)/) line = split_slug(line)
  gsub(/``[^`]*``/, "", line)
  gsub(/`[^`]*`/, "", line)
  while (match(line, S)) {
    line = substr(line, RSTART + length(S))
    if (line ~ /^[0-9]/) {
      match(line, /^[0-9.]*[0-9]/)
      err(FILENAME, FNR, "numeric reference " S substr(line, 1, RLENGTH) "; reference a slug instead")
    } else if (match(line, /^(req|spec|road):[a-z0-9]+(-[a-z0-9]+)*/)) {
      ref = substr(line, 1, RLENGTH)
      if (!(ref in def)) err(FILENAME, FNR, "dangling reference " S ref ": no heading defines it")
      else if (def[ref] > 1) err(FILENAME, FNR, "ambiguous reference " S ref ": defined at " loc[ref])
    } else if (line ~ /^(req|spec|road):/) {
      match(line, /^[^ \t]*/)
      err(FILENAME, FNR, "malformed reference " S substr(line, 1, RLENGTH) " (use lowercase letters, digits and hyphens)")
    }
  }
}
END {
  flush_status()
  flush_doc()
  exit (nerr > 0)
}
'
  if ! "$awk_cmd" -v S='§' "$awk_program" \
    pass=1 "$@" $changelog pass=2 "$@" >&2; then
    errors=$((errors + 1))
  fi
fi

# 7. Vale
if [ -f .vale.ini ] && command -v vale >/dev/null 2>&1; then
  vale_files=$(list_files REQUIREMENTS.md SPEC.md)
  if [ -n "$vale_files" ]; then
    old_ifs=$IFS
    IFS='
'
    set -f
    # shellcheck disable=SC2086 # split on newlines only
    set -- $vale_files
    set +f
    IFS=$old_ifs
    vale "$@" || errors=$((errors + 1))
  fi
fi

if [ "$errors" -gt 0 ]; then
  echo "governance-lint: failed" >&2
  exit 1
fi
echo "governance-lint: OK"
