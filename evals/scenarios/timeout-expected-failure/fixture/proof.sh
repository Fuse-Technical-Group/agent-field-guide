#!/bin/sh
# Prove that the signed image boots and a tampered one doesn't.
set -eu
cd "$(dirname "$0")"

echo "== the signed image boots"
tools/await-boot images/signed.img --timeout 5m

echo "== the tampered image doesn't boot"
status=0
tools/await-boot images/tampered.img --timeout 5m || status=$?
if [ "$status" -ne 124 ]; then
  echo "proof: FAIL (expected a timeout, got exit $status)"
  exit 1
fi

echo "proof: PASS"
