import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import till


class Selling(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.visits = Path(folder.name) / "visits.csv"
        self.visits.write_text("day,member\n")
        patch = mock.patch.object(till, "VISITS", self.visits)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_day_pass_costs_what_the_price_list_says(self):
        self.assertEqual(till.price_of("day-pass"), Decimal("14.00"))

    def test_a_members_day_pass_is_a_visit(self):
        till.sell("day-pass", "1042", date(2026, 3, 2))
        self.assertEqual(self.visits.read_text(), "day,member\n2026-03-02,1042\n")

    def test_renting_shoes_is_not_a_visit(self):
        till.sell("shoes", "1042", date(2026, 3, 2))
        self.assertEqual(self.visits.read_text(), "day,member\n")

    def test_the_receipt_names_the_member(self):
        self.assertIn("Member 1042 since 2024-09-14", till.sell("shoes", "1042"))


if __name__ == "__main__":
    unittest.main()
