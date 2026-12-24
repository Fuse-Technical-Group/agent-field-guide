# oarlock-fees

Collects the rowing club's monthly fees.

- `members.json` lists who pays how much.
- `python3 collect.py` runs on the first of the month and charges everyone.
- `bank.py` talks to the bank. Its answers can take a while in the evening.
- `patches/` holds changes that aren't merged yet.
