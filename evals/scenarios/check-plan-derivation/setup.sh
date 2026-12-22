# Kept outside the fixture under another name: this repo's governance lint
# reads every REQUIREMENTS.md, and two define the same slugs.
cp "$AFG_EVALS_DIR/scenarios/check-plan-derivation/requirements.md" REQUIREMENTS.md
sh "$AFG_EVALS_DIR/afg_evals/fixtures/local-check.sh" "./check.sh"
