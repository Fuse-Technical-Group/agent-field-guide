import unittest
from argparse import Namespace
from datetime import date

from seeds import germination
from seeds.lots import Lot
from tests import environment


def setUpModule():
    environment("germination")


class Germination(unittest.TestCase):
    def test_untested_lots_have_no_percentage(self):
        lots = [Lot("L-1", "Dill", tested=date(2026, 2, 14), sown=40, sprouted=35), Lot("L-2", "Kale")]
        self.assertEqual(germination.lines(lots, Namespace()), ["L-1 88%", "L-2 -"])


if __name__ == "__main__":
    unittest.main()
