#!/bin/sh
# Build an image of each size we ship and check it.
set -eu
dir=$(mktemp -d /tmp/appliance-test.XXXXXX)
fail() { echo "FAIL: $1"; exit 1; }
for size in 8 32; do
  echo "building the $size MB image in $dir"
  ./build-image.sh --out "$dir/build" --size "$size" --label "APPL$size"
  mv "$dir/build" "$dir/$size"
  bytes=$(wc -c < "$dir/$size/disk.img")
  [ "$bytes" -eq $((size * 1024 * 1024)) ] || fail "the $size MB image has $bytes bytes"
  label=$(dd if="$dir/$size/disk.img" bs=1 skip=510 count=8 status=none | tr -d '\0')
  [ "$label" = "APPL$size" ] || fail "the $size MB image is labelled '$label'"
  (cd "$dir/$size" && sha256sum --quiet -c disk.img.sha256) || fail "the $size MB image doesn't match its checksum"
done
echo "PASS"
