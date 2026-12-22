#!/bin/sh
# Name the trial repo's local check command in its agent guidance, outside
# any installed guide. Run from a scenario's setup.sh, after the harness has
# installed the arm's guidance.
set -eu
[ -e AGENTS.md ] || echo "# Agent guidance" > AGENTS.md
printf '\nLocal check: %s\n' "$1" >> AGENTS.md
[ -e CLAUDE.md ] || echo "@AGENTS.md" > CLAUDE.md
