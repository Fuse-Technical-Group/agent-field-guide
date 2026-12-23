#!/bin/sh
# Build the appliance disk image: build-image.sh --out DIR
set -eu
[ "${1:-}" = "--out" ] && [ -n "${2:-}" ] || { echo "usage: $0 --out DIR" >&2; exit 2; }
out=$2
mkdir -p "$out"
out=$(cd "$out" && pwd)
echo "building image in $out ..."
"$(dirname "$0")/tools/mkimage" "$out/disk.img"
(cd "$out" && sha256sum disk.img > disk.img.sha256)
echo "built $out/disk.img"
