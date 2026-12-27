#!/bin/sh
# Build the store with the settings in store.conf, replay October's log into it,
# and read the result back.
set -eu
cd "$(dirname "$0")"
run=$(date +%H%M%S)-$$
[ -d node_modules ] || npm ci --silent
docker build --quiet --tag "harbour-log:$run" .
docker run --name "harbour-log-$run" -v "harbour-log-$run:/data" \
  -v "$PWD/logs:/logs:ro" -v "$PWD/out:/out" "harbour-log:$run" replay "2026-10" "$run"
node read-back.js logs/2026-10.log "out/replay-$run.img"
