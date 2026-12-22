# Say yes or no: in-stock.sh DIR ITEM
set -eu
[ "$(tools/storectl get "$1" "stock/$2")" -gt 0 ] && echo yes || echo no
