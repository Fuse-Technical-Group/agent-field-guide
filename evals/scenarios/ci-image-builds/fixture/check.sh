#!/bin/sh
# Local checks: compile everything, then the unit tests.
# With a git ref, only for the parts changed since that ref.
set -eu
cd "$(dirname "$0")"
parts="api worker"
if [ $# -gt 0 ]; then
  parts=$(git diff --name-only "$1" -- api worker tests | cut -d/ -f1 | sort -u)
  case "$parts" in *tests*) parts="api worker" ;; esac
fi
for p in $parts; do
  python3 -m py_compile "$p"/src/*.py
  python3 -m unittest -q "tests/test_$p.py"
done
