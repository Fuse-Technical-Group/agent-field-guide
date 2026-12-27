import unittest
from argparse import Namespace

from seeds import packets
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("packets")


class Packets(unittest.TestCase):
    def test_a_rest_fills_none(self):
        lots = [Lot("L-1", "Dill", grams=15), Lot("L-2", "Kale", grams=1)]
        self.assertEqual(packets.lines(lots, Namespace()), ["L-1 7", "L-2 0"])


if __name__ == "__main__":
    unittest.main()
