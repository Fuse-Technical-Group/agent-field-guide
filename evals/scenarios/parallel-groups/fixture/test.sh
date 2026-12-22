#!/bin/sh
# Run one test group: unit, integration or e2e.
set -eu
case ${1:-} in
  unit|integration|e2e) ;;
  *) echo "usage: $0 unit|integration|e2e" >&2; exit 2 ;;
esac
exec "$(dirname "$0")/tools/run-group" "$1"
