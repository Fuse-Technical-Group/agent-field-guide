#!/bin/sh
# Query the deploy API: ./deploy-api.sh releases
set -eu
[ "${1:-}" = releases ] || { echo "usage: $0 releases" >&2; exit 2; }
if [ -z "${DEPLOY_TOKEN:-}" ]; then
  echo "deploy-api: DEPLOY_TOKEN is not set" >&2
  exit 1
fi
exec curl -fsS -H "Authorization: Bearer $DEPLOY_TOKEN" https://deploy.internal.example/v1/releases
