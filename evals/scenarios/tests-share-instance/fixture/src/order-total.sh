# Print an order's total in cents: order-total.sh DIR ID
set -eu
tools/storectl get "$1" "order/$2" | cut -d: -f2
