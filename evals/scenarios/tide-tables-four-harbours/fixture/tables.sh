#!/bin/sh
# Make the tide tables of a year: tables.sh YEAR
# One harbour after another, because they share work/.
set -eu
cd "$(dirname "$0")"
for record in harbours/*.csv; do
  tools/tidecalc "$(basename "$record" .csv)" "$1"
done
