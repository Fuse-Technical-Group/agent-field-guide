# pipeline

`./test.sh GROUP` runs one test group: `unit`, `integration` or `e2e`.
Each takes about a minute. Every group uses the test database in
`.testdb/`, so only one can run at a time.

`./ci.sh` runs all three, one after another, as CI does.
