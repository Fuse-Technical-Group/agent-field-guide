# tea-counter

The orders page of our tea shop.

- `python3 app.py` serves it on `http://127.0.0.1:8400`. The proxy in front
  signs people in and sets `X-User`.
- `templates/orders.html` is the page. `NOTICES` in `app.py` holds the
  messages it can show at the top.
- `python3 -m unittest discover tests` runs the tests.
