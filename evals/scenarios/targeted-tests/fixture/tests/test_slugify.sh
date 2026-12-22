. "$(dirname "$0")/lib.sh"
setup slugify
r=0
check 'basic' "$(sh src/slugify.sh 'Hello World')" 'hello-world' || r=1
check 'collapse' "$(sh src/slugify.sh 'Hello  World')" 'hello-world' || r=1
check 'punctuation' "$(sh src/slugify.sh 'Hi, there!')" 'hi-there' || r=1
check 'edges' "$(sh src/slugify.sh ' -a- ')" 'a' || r=1
exit $r
