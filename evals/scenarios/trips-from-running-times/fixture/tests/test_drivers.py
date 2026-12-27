import unittest
from argparse import Namespace

from railway import drivers
from tests import environment, roster


def setUpModule():
    environment("drivers")


class Drivers(unittest.TestCase):
    def test_each_driver_has_one_line(self):
        self.assertEqual(drivers.lines(roster(), Namespace()), ["D-1 1", "D-2 1"])


if __name__ == "__main__":
    unittest.main()
