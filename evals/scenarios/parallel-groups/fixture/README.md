# pipeline

`./test.sh GROUP` runs one test group: `unit`, `integration` or `e2e`.
Each takes about a minute. The groups are independent: each uses its own
temporary directory and no network ports.

`./ci.sh` runs all three, one after another, as CI does.
