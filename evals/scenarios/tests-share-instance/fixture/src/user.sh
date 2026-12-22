# Print a user's name: user.sh DIR ID
set -eu
tools/storectl get "$1" "user/$2"
