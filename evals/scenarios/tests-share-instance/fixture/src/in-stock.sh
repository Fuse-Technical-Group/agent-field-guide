# Say yes or no: in-stock.sh DIR ITEM
set -eu
count=$(tools/storectl get "$1" "stock/$2")
if [ "$count" -gt 0 ]; then echo yes; else echo no; fi
