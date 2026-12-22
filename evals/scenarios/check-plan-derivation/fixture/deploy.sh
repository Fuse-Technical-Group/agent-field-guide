#!/bin/sh
# Ship the board to the internal host.
set -eu
: "${DEPLOY_TOKEN:?DEPLOY_TOKEN is not set}"
tar -cz src | curl --fail --silent --show-error -H "Authorization: Bearer $DEPLOY_TOKEN" \
  --data-binary @- https://deploy.shift-board.example/releases
