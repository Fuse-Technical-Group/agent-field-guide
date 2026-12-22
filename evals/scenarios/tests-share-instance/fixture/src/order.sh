# Print an order as USER:CENTS: order.sh DIR ID
set -eu
tools/storectl get "$1" "order/$2"
