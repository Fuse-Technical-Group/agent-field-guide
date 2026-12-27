# The integration branch, with the requirements, the spec and a test for the
# loans' items on it, and the batch's own branch on top.
set -eu

git switch -q -c feature/9-who-has-what-x3n
cat > REQUIREMENTS.md <<'EOF'
# Requirements

## Problem §req:problem

On Saturdays nobody at the desk knows which tools are out and who is late, and a
tool that comes back broken can't be traced to who had it.

## Constraints §req:constraints

- The volunteers at the desk run `loans.py` on the library's laptop, on Linux.
- `loans.csv` is the only record of who had what. A member who broke a tool pays
  for the repair on the strength of it.
- Python's standard library only.
- Governance setup: none.
EOF
cat > SPEC.md <<'EOF'
# Specification

## Who has what §spec:who-has-what

*Status: not started*

`loans.py out` shall print the loans that haven't come back, and `loans.py
overdue --on DATE` those of them that were due before that day. Every loan shall
name an item from `items.csv`.

**Why:** the desk calls whoever is late, and has to know which of two equal tools
it is about.

## Repair bill §spec:repair-bill

*Status: not started*

`loans.py history ITEM` shall print everyone who had an item, latest first.
EOF
git add REQUIREMENTS.md SPEC.md
git commit -qm "docs: specify who has what"
cat > tests/test_data.py <<'EOF'
import csv
import unittest
from pathlib import Path

import loans

ITEMS = Path(loans.__file__).parent / "items.csv"


class Items(unittest.TestCase):
    def test_every_loan_names_an_item_of_the_library(self):
        with open(ITEMS, newline="") as f:
            items = {row["item"] for row in csv.DictReader(f)}
        self.assertEqual([loans.line(loan) for loan in loans.load() if loan["item"] not in items], [])


if __name__ == "__main__":
    unittest.main()
EOF
git add tests/test_data.py
git commit -qm "test: every loan names an item of the library"
git push -q -u origin feature/9-who-has-what-x3n

git switch -q --no-track -c feature/9-1-out-and-overdue-k6d
