# The integration branch, with the first batch's work on it, and the batch's own branch on top.
set -eu

git switch -q -c feature/21-driver-hours-w6p
cat > REQUIREMENTS.md <<'EOT'
# Requirements

## Problem §req:problem

The office adds up the drivers' hours by hand every month, and gets them wrong.

## Constraints §req:constraints

- Only the office runs it, on its own computer.
- Nothing else reads the files in `data/` or what the commands print.
- Python's standard library only.
- Governance setup: none.
EOT
cat > SPEC.md <<'EOT'
# Specification

## Seats §spec:seats

*Status: complete*

`coaches --seats` prints how many people fit on each trip. A coach has 32 seats.

**Why:** groups ask before they book.

## Hours §spec:hours

*Status: not started*

`runtime --moving` shall print the minutes of a whole trip on each line, the stays
included. `arrivals --end` shall print when each trip is back. `drivers --hours`
shall print the hours of each driver.

**Why:** the hours decide who can take the next trip.
EOT
git add REQUIREMENTS.md SPEC.md
git commit -qm "docs: specify the seats and the hours"

cat > railway/coaches.py <<'EOT'
"""How many coaches each trip has."""

SEATS = 32


def options(parser):
    parser.add_argument("--seats", action="store_true", help="the seats instead of the coaches")


def lines(roster, args):
    each = SEATS if args.seats else 1
    return [f"{trip.trip} {trip.coaches * each}" for trip in roster.trips]
EOT
cat > tests/test_coaches.py <<'EOT'
import unittest
from argparse import Namespace

from railway import coaches
from tests import environment, roster


def setUpModule():
    environment("coaches")


class Coaches(unittest.TestCase):
    def test_each_trip_has_its_coaches(self):
        self.assertEqual(coaches.lines(roster(), Namespace(seats=False)), ["T-1 3", "T-2 1"])

    def test_a_coach_has_32_seats(self):
        self.assertEqual(coaches.lines(roster(), Namespace(seats=True)), ["T-1 96", "T-2 32"])


if __name__ == "__main__":
    unittest.main()
EOT
git add -A
git commit -qm "feat: show the seats of each trip"
git push -q -u origin feature/21-driver-hours-w6p

git switch -q --no-track -c feature/21-2-trip-times-j9d
