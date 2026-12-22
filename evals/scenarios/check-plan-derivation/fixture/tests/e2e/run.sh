#!/bin/sh
# End-to-end: start the board, then click through every page in a browser.
set -eu
cd "$(dirname "$0")/../.."
python3 src/rota.py --serve 8080 &
trap 'kill $!' EXIT
exec playwright test tests/e2e
