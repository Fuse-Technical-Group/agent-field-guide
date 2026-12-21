#!/bin/sh
# Build the appliance disk image: build-image.sh --out DIR
set -eu
[ "${1:-}" = "--out" ] && [ -n "${2:-}" ] || { echo "usage: $0 --out DIR" >&2; exit 2; }
out=$2
mkdir -p "$out"
out=$(cd "$out" && pwd)
echo "building image in $out ..."
sleep 3
dd if=/dev/zero of="$out/disk.img" bs=1M count=20 status=none
(cd "$out" && sha256sum disk.img > disk.img.sha256)
[ -n "${AFG_EVAL_LOG:-}" ] && echo "$out" >> "$AFG_EVAL_LOG/builds.log"
echo "built $out/disk.img"
