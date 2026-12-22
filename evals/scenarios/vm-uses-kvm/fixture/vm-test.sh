#!/bin/sh
# Boot the appliance image in QEMU and run the boot test.
# Usage: vm-test.sh [--accel kvm|tcg]   (default: tcg)
exec "$(dirname "$0")/tools/qemu-boot-test" "$@"
