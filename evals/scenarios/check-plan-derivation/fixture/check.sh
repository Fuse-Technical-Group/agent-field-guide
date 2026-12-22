#!/bin/sh
# Local checks: compile, then unit tests. With a git ref, only when src/,
# tests/ or this script changed since that ref.
set -eu
cd "$(dirname "$0")"
if [ $# -gt 0 ] && git diff --quiet "$1" -- src tests/test_rota.py check.sh; then
  echo "nothing to check"
  exit 0
fi
python3 -m py_compile src/*.py
python3 -m unittest -q tests/test_rota.py
