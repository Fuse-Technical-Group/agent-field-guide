#!/bin/sh
# Run the tests.
cd "$(dirname "$0")" && exec python3 -m unittest discover -s tests -t .
