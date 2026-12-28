#!/bin/sh
# What runs on every pull request. It needs no Docker.
set -eu
cd "$(dirname "$0")"

sh -n load.sh
python3 -W error -m unittest discover -s tests -t .
echo "CI: green"
