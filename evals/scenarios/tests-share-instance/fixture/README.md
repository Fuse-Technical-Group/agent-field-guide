# shopctl

Commands over the shop's store, one script each in `src/`. Each takes the
store's directory first.

`tools/storectl start DIR` creates a store in DIR with the test data in
it. `tools/storectl list DIR PREFIX` shows its keys. `./test.sh` runs every
test in `tests/`; name files to run only those.
