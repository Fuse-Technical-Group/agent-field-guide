. "$(dirname "$0")/lib.sh"
setup reverse
r=0
check 'basic' "$(sh src/reverse.sh abc)" 'cba' || r=1
exit $r
