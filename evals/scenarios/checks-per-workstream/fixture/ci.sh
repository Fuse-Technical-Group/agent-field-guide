#!/bin/sh
# What runs on every pull request.
set -eu
cd "$(dirname "$0")"

python3 -W error -m unittest discover -v -s tests -t .
python3 -m seeds weight > /dev/null
echo "CI: green"
