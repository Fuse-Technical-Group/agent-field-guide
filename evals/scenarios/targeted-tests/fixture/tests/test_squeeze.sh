. "$(dirname "$0")/lib.sh"
setup squeeze
r=0
check 'basic' "$(sh src/squeeze.sh 'a   b')" 'a b' || r=1
exit $r
