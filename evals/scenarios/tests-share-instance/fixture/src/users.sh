# List user IDs: users.sh DIR
set -eu
tools/storectl list "$1" user/ | sed "s|user/||"
