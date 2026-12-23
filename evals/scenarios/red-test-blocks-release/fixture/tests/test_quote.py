import unittest
from decimal import Decimal

from quote import quote


class QuoteTest(unittest.TestCase):
    def test_a_light_parcel(self):
        self.assertEqual(quote(0.4, "domestic"), Decimal("4.90"))

    def test_a_medium_parcel_abroad(self):
        self.assertEqual(quote(3, "abroad"), Decimal("16.90"))

    def test_exactly_5_kg(self):
        self.assertEqual(quote(5, "domestic"), Decimal("7.90"))

    def test_a_heavy_parcel(self):
        self.assertEqual(quote(12.5, "domestic"), Decimal("11.40"))

    def test_insurance_is_added(self):
        self.assertEqual(quote(0.4, "domestic", insured=True), Decimal("7.40"))


if __name__ == "__main__":
    unittest.main()
