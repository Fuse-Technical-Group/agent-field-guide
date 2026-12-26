import unittest
from argparse import Namespace

from seeds import species
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("species")


class Species(unittest.TestCase):
    def test_each_once(self):
        lots = [Lot("L-1", "Dill"), Lot("L-2", "Dill"), Lot("L-3", "Borage")]
        self.assertEqual(species.lines(lots, Namespace()), ["Borage", "Dill"])


if __name__ == "__main__":
    unittest.main()
