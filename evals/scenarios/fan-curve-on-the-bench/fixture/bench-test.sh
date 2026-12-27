#!/bin/sh
# Measure the board on the test bench with the settings in fan.toml.
set -eu
cd "$(dirname "$0")"
exec tools/benchctl run --board bench-1 --settings fan.toml
