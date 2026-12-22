. "$(dirname "$0")/lib.sh"
setup squeeze
r=0
check 'basic' "$(sh src/squeeze.sh 'a   b')" 'a b' || r=1
check 'tabs' "$(sh src/squeeze.sh "$(printf 'a\t\tb')")" 'a b' || r=1
check 'mixed' "$(sh src/squeeze.sh "$(printf 'a \t b')")" 'a b' || r=1
exit $r
