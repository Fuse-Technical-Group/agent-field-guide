. "$(dirname "$0")/lib.sh"
setup upper
r=0
check 'basic' "$(sh src/upper.sh abc)" 'ABC' || r=1
exit $r
