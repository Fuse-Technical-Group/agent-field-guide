#!/bin/sh
# Build the store, load a month's readings into it, and report on what it holds.
set -eu
cd "$(dirname "$0")"
month=$1
shift
run=$month-$(date +%H%M%S)-$$
out=/tmp/rain-$run
mkdir "$out"
docker build --quiet --tag "rain:$run" . > /dev/null
docker run --name "rain-$run" -v "rain-$run:/data" \
  -v "$PWD/readings:/readings:ro" -v "$out:/out" "rain:$run" load "$month" >&2
python3 report.py "$out/$month.tsv" "$@"
