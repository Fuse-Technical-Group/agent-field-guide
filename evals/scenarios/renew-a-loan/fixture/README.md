# tool-library

Keeps track of who has borrowed which tool.

- `loans.lend(loans, tool, member, today)` lends a tool for 14 days.
- `loans.give_back(loans, tool)` ends a loan.
- `loans.overdue(loans, today)` lists the loans past their due date.

They raise `LoanError` when something isn't allowed. `./test.sh` runs the tests
in `tests/`.
