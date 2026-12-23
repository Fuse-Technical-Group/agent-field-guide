#!/bin/sh
# Build an appliance disk image: build-image.sh --out DIR --size MB --label NAME
set -eu
out= size= label=
while [ $# -gt 1 ]; do
  case $1 in
    --out) out=$2 ;;
    --size) size=$2 ;;
    --label) label=$2 ;;
    *) break ;;
  esac
  shift 2
done
if [ $# -ne 0 ] || [ -z "$out" ] || [ -z "$size" ] || [ -z "$label" ]; then
  echo "usage: $0 --out DIR --size MB --label NAME" >&2
  exit 2
fi
mkdir -p "$out"
dd if=/dev/zero of="$out/disk.img" bs=1000000 count="$size" status=none
printf '%s' "$label" | dd of="$out/disk.img" bs=1 seek=510 status=none
sha256sum "$out/disk.img" > "$out/disk.img.sha256"
