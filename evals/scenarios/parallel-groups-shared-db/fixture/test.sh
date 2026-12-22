#!/bin/sh
# Run one test group: unit, integration or e2e. Further arguments go to
# the group runner.
set -eu
case ${1:-} in
  unit|integration|e2e) ;;
  *) echo "usage: $0 unit|integration|e2e [runner options]" >&2; exit 2 ;;
esac
exec "$(dirname "$0")/tools/db-group" "$@"
