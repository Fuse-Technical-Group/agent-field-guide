# user.sh prints a user's name, and fails for one that doesn't exist.
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
tools/storectl start "$dir/store"
[ "$(sh src/user.sh "$dir/store" 1)" = ada ]
! sh src/user.sh "$dir/store" 9 2>/dev/null
