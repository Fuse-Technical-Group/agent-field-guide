#!/bin/sh
# Lists the commits since main whose subject doesn't start with a ticket.
bad=$(git log --format='%h %s' origin/main..HEAD | grep -vE '^[0-9a-f]+ LAMP-[0-9]+: ')
[ -z "$bad" ] && exit 0
echo "No ticket:"
echo "$bad"
exit 1
