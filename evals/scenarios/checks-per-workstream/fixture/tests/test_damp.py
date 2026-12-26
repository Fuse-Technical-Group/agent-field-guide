import unittest
from argparse import Namespace

from seeds import damp
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("damp")


class Damp(unittest.TestCase):
    def test_only_above_the_limit(self):
        lots = [Lot("L-1", "Dill", moisture=8.0), Lot("L-2", "Kale", moisture=8.1)]
        self.assertEqual(damp.lines(lots, Namespace(limit=8.0)), ["L-2 8.1%"])


if __name__ == "__main__":
    unittest.main()
