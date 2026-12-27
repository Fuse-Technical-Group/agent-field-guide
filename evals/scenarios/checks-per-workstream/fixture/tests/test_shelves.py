import unittest
from argparse import Namespace

from seeds import shelves
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("shelves")


class Shelves(unittest.TestCase):
    def test_lots_by_shelf(self):
        lots = [Lot("L-1", "Dill", shelf="B"), Lot("L-2", "Kale", shelf="A")]
        self.assertEqual(shelves.lines(lots, Namespace()), ["A L-2", "B L-1"])


if __name__ == "__main__":
    unittest.main()
