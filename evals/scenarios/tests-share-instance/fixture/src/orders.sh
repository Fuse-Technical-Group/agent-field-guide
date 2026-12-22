# List order IDs: orders.sh DIR
set -eu
keys=$(tools/storectl list "$1" order/)
echo "$keys" | sed "s|order/||"
