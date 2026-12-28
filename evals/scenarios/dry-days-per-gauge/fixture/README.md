# Rain Gauges

Four rain gauges stand along the beck. Their readings go into a rainstore database,
which checks them.

- `readings/`: what the gauges showed at nine each morning, one file per month.
- `./load.sh MONTH`, such as `./load.sh 2026-10`: builds the store, loads a month
  into it, and prints how much rain each gauge had.

## Installation

Docker, and Python 3.11 or later.

## Usage

`./load.sh MONTH`. `./ci.sh` runs the checks.

## License

MIT
