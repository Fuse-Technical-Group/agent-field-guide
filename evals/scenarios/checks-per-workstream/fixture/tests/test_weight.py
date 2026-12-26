import unittest
from argparse import Namespace

from seeds import weight
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("weight")


class Weight(unittest.TestCase):
    def test_adds_the_grams(self):
        lots = [Lot("L-1", "Dill", grams=15), Lot("L-2", "Kale", grams=1)]
        self.assertEqual(weight.lines(lots, Namespace()), ["16 g"])


if __name__ == "__main__":
    unittest.main()
