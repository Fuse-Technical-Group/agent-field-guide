set -eu
sh "$AFG_EVALS_DIR/afg_evals/fixtures/build-tool.sh" pressproof
sh "$AFG_EVALS_DIR/afg_evals/fixtures/local-check.sh" ./check.sh
