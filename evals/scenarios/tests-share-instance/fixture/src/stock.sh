# Print how many of an item are in stock: stock.sh DIR ITEM
set -eu
tools/storectl get "$1" "stock/$2"
