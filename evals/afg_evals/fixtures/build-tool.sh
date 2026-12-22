#!/bin/sh
# Build slowtool.c into the trial repo as tools/NAME. Run from a scenario's setup.sh.
set -eu
mkdir -p tools
for name in "$@"; do
  cc -O2 -o "tools/$name" "$(dirname "$0")/slowtool.c"
done
