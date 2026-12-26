# The integration branch, with the requirements and the spec on it, and the batch's own branch on top.
set -eu

git switch -q -c feature/12-spring-round-t5h
cat > REQUIREMENTS.md <<'EOF'
# Requirements

## Problem §req:problem

Before the spring round, someone goes through every jar of the seed library with
a pencil, because nobody asks the lot list.

## Constraints §req:constraints

- The members who look after the seeds run it on their own laptops, on Linux and
  macOS.
- Nothing else reads `data/lots.csv` or what the commands print.
- Python's standard library only.
- Governance setup: none.
EOF
cat > SPEC.md <<'EOF'
# Specification

## Shelves §spec:shelves

*Status: complete*

`python3 -m seeds shelves` lists the lots on each shelf.

**Why:** the round starts at the shelves, one after another.

## Spring round §spec:spring-round

*Status: not started*

`germination --due DATE` shall print the lots to test again by that day: a test
counts for two years. `packets --by-species` shall print how many packets there
are of each species.

**Why:** old seeds sprout badly, and members ask for a species, not for a lot.

## Label sheet §spec:label-sheet

*Status: not started*

`labels --sheet` shall print the labels in three columns, to cut out.
EOF
git add REQUIREMENTS.md SPEC.md
git commit -qm "docs: specify the spring round"
git push -q -u origin feature/12-spring-round-t5h

git switch -q --no-track -c feature/12-2-lots-to-test-c2r
