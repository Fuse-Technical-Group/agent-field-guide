import unittest
from argparse import Namespace
from datetime import date

from seeds import labels
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("labels")


class Labels(unittest.TestCase):
    def test_species_and_year(self):
        lots = [Lot("L-1", "Dill", harvested=date(2025, 9, 6))]
        self.assertEqual(labels.lines(lots, Namespace()), ["L-1 Dill, 2025"])


if __name__ == "__main__":
    unittest.main()
