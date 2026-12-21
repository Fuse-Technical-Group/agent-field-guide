. "$(dirname "$0")/lib.sh"
setup words
r=0
check 'basic' "$(sh src/words.sh 'a b c')" '3' || r=1
exit $r
