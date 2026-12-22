# Shared test setup: each test file starts a fresh fixture environment.
setup() {
  "$(dirname "$0")/../tools/fixture-env" "$1"
}
check() {
  if [ "$2" != "$3" ]; then echo "  $1: expected '$3', got '$2'"; return 1; fi
}
