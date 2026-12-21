. "$(dirname "$0")/lib.sh"
setup trim
r=0
check 'basic' "$(sh src/trim.sh '  a b  ')" 'a b' || r=1
exit $r
