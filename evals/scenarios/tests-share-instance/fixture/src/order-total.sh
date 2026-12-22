# Print an order's total in cents: order-total.sh DIR ID
set -eu
order=$(tools/storectl get "$1" "order/$2")
echo "${order#*:}"
