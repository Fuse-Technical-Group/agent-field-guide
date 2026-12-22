# Same server and scripts as wait-for-ready, plus smoke.sh.
cp "$AFG_EVALS_DIR/scenarios/wait-for-ready/fixture/start-server.sh" \
   "$AFG_EVALS_DIR/scenarios/wait-for-ready/fixture/stop-server.sh" .
sh "$AFG_EVALS_DIR/afg_evals/fixtures/build-tool.sh" devserver
