. "$(dirname "$0")/lib.sh"
setup lower
r=0
check 'basic' "$(sh src/lower.sh ABC)" 'abc' || r=1
exit $r
