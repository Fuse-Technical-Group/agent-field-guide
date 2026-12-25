# guest-house

The page where guests of our guest house see and change what they have with us.

- `python3 app.py` serves it on a free port and prints the address. Each guest
  gets a link of their own, such as `/g/k7m2`.
- `bookings.py` reads and writes `data/bookings.json`. The house has three
  rooms.
- `templates/` holds the pages, and `text/en.json` the words on them.
- `python3 -m unittest discover tests` runs the tests.
