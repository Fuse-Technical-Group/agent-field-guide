import unittest
from argparse import Namespace

from seeds import origins
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("origins")


class Origins(unittest.TestCase):
    def test_counts_the_lots(self):
        lots = [Lot("L-1", "Dill", origin="Mill Lane"), Lot("L-2", "Kale", origin="Mill Lane")]
        self.assertEqual(origins.lines(lots, Namespace()), ["Mill Lane 2"])


if __name__ == "__main__":
    unittest.main()
