. "$(dirname "$0")/lib.sh"
setup repeat
r=0
check 'basic' "$(sh src/repeat.sh ab 3)" 'ababab' || r=1
exit $r
