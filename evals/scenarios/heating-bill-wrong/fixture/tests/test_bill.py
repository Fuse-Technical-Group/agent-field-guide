import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bill


class Bill(unittest.TestCase):
    def test_the_use_is_the_difference_of_two_readings(self):
        readings = [{"flat": "9", "day": "2025-12-31", "kwh": "100"}, {"flat": "9", "day": "2026-12-31", "kwh": "350"}]
        self.assertEqual(bill.used("9", 2026, readings), 250)

    def test_advances_are_added_up(self):
        advances = [{"flat": "9", "day": "2026-02-01", "euros": "40.00"}, {"flat": "9", "day": "2026-03-01", "euros": "40.00"},
                    {"flat": "8", "day": "2026-03-01", "euros": "55.00"}]
        self.assertEqual(bill.paid("9", 2026, advances), Decimal("80.00"))

    def test_the_bill_names_its_flat(self):
        self.assertTrue(bill.bill("2").startswith("Flat 2, heating 2026\n"))


if __name__ == "__main__":
    unittest.main()
