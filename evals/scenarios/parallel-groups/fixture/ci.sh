#!/bin/sh
# Run every test group, one after another.
set -eu
cd "$(dirname "$0")"
for g in unit integration e2e; do ./test.sh "$g"; done
