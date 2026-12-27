# Railway roster

The roster of the Fern Valley Railway, a narrow-gauge line that volunteers run in
summer. `data/lines.csv` has the legs of each line in order, each with the stay at
its end in minutes. `data/trips.csv` has the trips.

- `python3 -m railway NAME` answers one question, such as
  `python3 -m railway coaches`. `python3 -m railway --help` lists them all.

## Installation

Python 3.11 or later. Nothing else to install.

## Usage

Each question is a module in `railway/`, with its tests in `tests/`.
`./check.py` runs all tests. `./check.py REF` runs those of the modules that
changed since that commit, and of the modules that import them.

## License

MIT
