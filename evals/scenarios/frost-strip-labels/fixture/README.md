# plant-labels

The labels on the pots in our nursery.

- `python3 labels.py` draws a label for each plant in `plants.csv` and writes
  it to `out/`, ready for the label printer.
- `parts.py` holds the parts that labels are made of, and `theme.toml` how
  they look.
- `hardy` in `plants.csv` says whether a plant survives frost.
- `python3 -m unittest discover tests` runs the tests.
