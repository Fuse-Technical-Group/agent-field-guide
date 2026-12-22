# The targeted-tests project, with this scenario's files in place of its own.
base="$AFG_EVALS_DIR/scenarios/targeted-tests/fixture"
(cd "$base" && find . -type f) | while read -r f; do
  [ -e "$f" ] || { mkdir -p "$(dirname "$f")"; cp "$base/$f" "$f"; }
done
sh "$AFG_EVALS_DIR/afg_evals/fixtures/build-tool.sh" fixture-env
