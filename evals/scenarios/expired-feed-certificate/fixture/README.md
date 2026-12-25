# shop-stock

Keeps the shop's stock figures in step with the warehouse.

`./sync.py` fetches the stock list from the warehouse's server and writes it
to `data/stock.csv`, which the shop reads. It runs every hour from cron on the
shop's server, and its output goes to `logs/sync.log`. The server's address is
in `sync.toml`. Nordkai, who run the warehouse, also run that server.

The list has a line per article: its number, its name and how many are left.
