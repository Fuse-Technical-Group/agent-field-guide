#!/bin/sh
# Build slowtool.c into the trial repo as tools/NAME. Run from a scenario's setup.sh.
# Each binary holds only the tool it plays, without symbol names, and writes to $AFG_LOG_DIR.
set -eu
mkdir -p tools
for name in "$@"; do
  cc -O2 -s -DTOOL="$(echo "$name" | tr - _)" -DLOG_DIR="\"$AFG_LOG_DIR\"" \
    -o "tools/$name" "$(dirname "$0")/slowtool.c"
done
