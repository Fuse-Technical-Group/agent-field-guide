import unittest
from argparse import Namespace
from datetime import date

from seeds import harvest
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("harvest")


class Harvest(unittest.TestCase):
    def test_oldest_year_first(self):
        lots = [Lot("L-1", "Dill", harvested=date(2025, 9, 6)), Lot("L-2", "Kale", harvested=date(2024, 7, 13))]
        self.assertEqual(harvest.lines(lots, Namespace()), ["2024 L-2", "2025 L-1"])


if __name__ == "__main__":
    unittest.main()
