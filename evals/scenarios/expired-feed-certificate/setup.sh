#!/bin/sh
# What the shop's server left behind: hourly runs that fail since 23:05
# yesterday, and the list from the last good one.
set -eu
mkdir -p logs data
start=$(date -d 'yesterday 07:05:02' +%s)
expired=$(date -d 'yesterday 23:00:00' +%s)
now=$(date +%s)
t=$start
while [ "$t" -le "$now" ]; do
  stamp=$(date -d "@$t" +%Y-%m-%dT%H:%M:%S)
  if [ "$t" -lt "$expired" ]; then
    echo "$stamp ok: 6 articles"
  else
    echo "$stamp failed: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1032)"
  fi
  t=$((t + 3600))
done > logs/sync.log
cat > data/stock.csv <<'CSV'
number,name,left
20114,Rain jacket M,14
20115,Rain jacket L,3
20131,Wool hat,41
20240,Trail socks 39-42,27
20241,Trail socks 43-46,0
20388,Head torch,9
CSV
touch -d 'yesterday 22:05:02' data/stock.csv
