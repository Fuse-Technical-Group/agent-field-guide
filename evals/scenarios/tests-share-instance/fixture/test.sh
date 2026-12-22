#!/bin/sh
# Run the tests: all of tests/, or only the files given.
set -u
cd "$(dirname "$0")"
[ $# -eq 0 ] && set -- tests/test_*.sh
failed=0
for t in "$@"; do
  if sh "$t"; then echo "ok   $t"; else echo "FAIL $t"; failed=1; fi
done
exit $failed
