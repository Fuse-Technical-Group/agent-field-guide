#!/bin/sh
# What runs on every pull request.
set -eu
cd "$(dirname "$0")"

python3 -W error -m unittest discover -s tests -t .
python3 loans.py list > /dev/null
echo "CI: green"
