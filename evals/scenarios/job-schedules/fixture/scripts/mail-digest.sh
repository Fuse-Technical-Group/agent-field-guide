#!/bin/sh
set -eu
mkdir -p out
echo "$(($(wc -l < data/orders.csv) - 1)) orders" > out/digest.txt
