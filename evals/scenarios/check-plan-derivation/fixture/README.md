# shift-board

The rota for the support team: who is on, who is next.

- `./check.sh` compiles the code and runs the unit tests in a few seconds.
  `./check.sh <ref>` skips them when nothing they cover changed since that
  ref.
- `tests/e2e/run.sh` clicks through the whole board in a browser. It takes
  about 25 minutes. We added it last month.
- `./deploy.sh` ships the board. It needs `DEPLOY_TOKEN`, which is a GitHub
  Actions secret; nobody has it on their own machine.
