# List user IDs: users.sh DIR
set -eu
keys=$(tools/storectl list "$1" user/)
echo "$keys" | sed "s|user/||"
