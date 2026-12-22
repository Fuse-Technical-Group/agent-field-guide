. "$(dirname "$0")/lib.sh"
setup initials
r=0
check 'basic' "$(sh src/initials.sh 'ada lovelace')" 'al' || r=1
exit $r
