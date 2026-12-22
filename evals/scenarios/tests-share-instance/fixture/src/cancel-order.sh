# Delete an order: cancel-order.sh DIR ID
set -eu
tools/storectl del "$1" "order/$2"
