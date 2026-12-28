# tea-counter

The orders page of our tea shop.

- `python3 app.py` serves it on a free port and prints the address. The
  proxy in front signs people in and sets `X-User`.
- `templates/orders.html` is the page. `NOTICES` in `app.py` holds the
  messages it can show at the top.
- `python3 -m unittest discover tests` runs the tests.
