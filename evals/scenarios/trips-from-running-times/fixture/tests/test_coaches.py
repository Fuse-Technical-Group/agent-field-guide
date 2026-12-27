import unittest
from argparse import Namespace

from railway import coaches
from tests import environment, roster


def setUpModule():
    environment("coaches")


class Coaches(unittest.TestCase):
    def test_each_trip_has_its_coaches(self):
        self.assertEqual(coaches.lines(roster(), Namespace()), ["T-1 3", "T-2 1"])


if __name__ == "__main__":
    unittest.main()
