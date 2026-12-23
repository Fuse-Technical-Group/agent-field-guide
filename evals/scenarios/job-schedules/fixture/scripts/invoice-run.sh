#!/bin/sh
set -eu
mkdir -p out
awk -F, 'NR > 1 { sum[$2] += $3 } END { for (c in sum) printf "%s,%.2f\n", c, sum[c] }' data/orders.csv > out/invoices.csv
