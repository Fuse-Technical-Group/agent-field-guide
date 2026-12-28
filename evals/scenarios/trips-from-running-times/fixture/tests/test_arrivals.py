import unittest
from argparse import Namespace

from railway import arrivals
from tests import environment, roster


def setUpModule():
    environment("arrivals")


class Arrivals(unittest.TestCase):
    def test_each_trip_has_its_start(self):
        self.assertEqual(arrivals.lines(roster(), Namespace()), ["T-1 2027-06-05 09:30", "T-2 2027-06-05 23:50"])


if __name__ == "__main__":
    unittest.main()
