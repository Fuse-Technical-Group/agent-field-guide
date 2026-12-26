# Seed library

The seed library of the allotments keeps its lots in jars: `data/lots.csv` has a
line for each. Members take seeds home in packets of 2 g.

- `python3 -m seeds NAME` answers one question about the lots, such as
  `python3 -m seeds packets`. `python3 -m seeds --help` lists them all.

## Installation

Python 3.11 or later. Nothing else to install.

## Usage

Each question is a module in `seeds/`, with its tests in `tests/`:
`python3 -m unittest tests.test_weight` runs those of one module. `./ci.sh` is
what runs on a pull request.

## License

MIT
