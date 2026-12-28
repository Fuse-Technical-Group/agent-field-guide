import unittest
from argparse import Namespace

from railway import stops
from tests import environment, roster


def setUpModule():
    environment("stops")


class Stops(unittest.TestCase):
    def test_a_line_has_its_stops_in_order(self):
        self.assertEqual(stops.lines(roster(), Namespace()), ["Pier Lock Depot", "Moor Depot"])


if __name__ == "__main__":
    unittest.main()
