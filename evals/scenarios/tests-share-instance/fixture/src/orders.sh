# List order IDs: orders.sh DIR
set -eu
tools/storectl list "$1" order/ | sed "s|order/||"
