. "$(dirname "$0")/lib.sh"
setup chars
r=0
check 'basic' "$(sh src/chars.sh abc)" '3' || r=1
exit $r
