# house-heating

The yearly heating bills for the flats in our house.

- `python3 bill.py 4` prints the bill for flat 4, and `python3 bill.py` the
  bills for all flats.
- `costs.toml` holds the year, the price of a kWh and the costs of heating the
  stairs and the laundry room.
- `data/` holds the flats, their meter readings and the advances they paid.
- `python3 -m unittest discover tests` runs the tests.
