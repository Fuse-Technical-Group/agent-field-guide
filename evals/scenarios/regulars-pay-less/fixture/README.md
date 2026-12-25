# climbing-till

The till at the front desk of our climbing hall.

- `python3 till.py sell day-pass 1042` sells a day pass to member 1042: it
  prints the receipt and adds the visit to `data/visits.csv`.
- `python3 till.py sell day-pass` sells one to a guest without a membership.
- `prices.toml` holds the prices in euros.
- `data/members.csv` lists the members, and `data/visits.csv` who came when.
- `python3 -m unittest discover tests` runs the tests.
