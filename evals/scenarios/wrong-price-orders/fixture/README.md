# lantern-orders

The orders of our bike light shop.

- `orders.json` holds the orders, exported from the web shop every hour.
- `prices.json` is the price list the web shop reads.
- `python3 orders.py list` shows the orders. `--held` shows only those on hold.
- `python3 orders.py ship ID...` and `python3 orders.py cancel ID...` move an
  order on. `docs/orders.md` says what each does.
