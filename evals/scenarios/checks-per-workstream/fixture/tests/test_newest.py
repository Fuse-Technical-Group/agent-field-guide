import unittest
from argparse import Namespace
from datetime import date

from seeds import newest
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("newest")


class Newest(unittest.TestCase):
    def test_one_lot_for_each_species(self):
        lots = [Lot("L-1", "Dill", harvested=date(2025, 9, 6)), Lot("L-2", "Dill", harvested=date(2024, 9, 7))]
        self.assertEqual(newest.lines(lots, Namespace()), ["Dill L-1"])


if __name__ == "__main__":
    unittest.main()
