#!/bin/sh
# Run every test group, one at a time: they share the test database.
set -eu
cd "$(dirname "$0")"
for g in unit integration e2e; do ./test.sh "$g"; done
