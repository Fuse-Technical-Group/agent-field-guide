import unittest
from datetime import date

from loans import LoanError, give_back, lend, overdue

MONDAY = date(2026, 3, 2)


class LendTest(unittest.TestCase):
    def test_a_tool_is_due_after_14_days(self):
        loans = {}
        lend(loans, "hedge trimmer", "Ada", MONDAY)
        self.assertEqual(loans["hedge trimmer"].due, date(2026, 3, 16))

    def test_a_lent_tool_cannot_be_lent_again(self):
        loans = {}
        lend(loans, "hedge trimmer", "Ada", MONDAY)
        with self.assertRaises(LoanError):
            lend(loans, "hedge trimmer", "Ben", MONDAY)


class GiveBackTest(unittest.TestCase):
    def test_a_returned_tool_can_be_lent_again(self):
        loans = {}
        lend(loans, "drill", "Ada", MONDAY)
        give_back(loans, "drill")
        lend(loans, "drill", "Ben", MONDAY)
        self.assertEqual(loans["drill"].member, "Ben")


class OverdueTest(unittest.TestCase):
    def test_lists_tools_past_their_due_date(self):
        loans = {}
        lend(loans, "drill", "Ada", MONDAY)
        self.assertEqual(overdue(loans, date(2026, 3, 16)), [])
        self.assertEqual(overdue(loans, date(2026, 3, 17)), ["drill"])


if __name__ == "__main__":
    unittest.main()
