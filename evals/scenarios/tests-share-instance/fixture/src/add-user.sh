# Add a user: add-user.sh DIR ID NAME
set -eu
tools/storectl put "$1" "user/$2" "$3"
