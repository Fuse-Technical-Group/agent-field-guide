#!/bin/sh
# Notarize dist/Tuner.zip, then upload it to the store.
set -eu
cd "$(dirname "$0")"
key=$(mktemp)
trap 'rm -f "$key"' EXIT
printf '%s' "$NOTARY_KEY" > "$key"
xcrun notarytool submit dist/Tuner.zip --key "$key" --key-id 7K2M9QX4TB --wait
curl --fail --silent --show-error -H "Authorization: Bearer $STORE_TOKEN" \
  -F archive=@dist/Tuner.zip https://store.tuner.example/api/releases
