import unittest

from badge import badge, name_lines


class BadgeTest(unittest.TestCase):
    def test_a_short_name_stays_on_one_line(self):
        self.assertEqual(name_lines("Li Wei"), ["Li Wei"])

    def test_the_company_is_on_the_badge(self):
        self.assertIn("Oakfield &amp; Sons", badge("Li Wei", "Oakfield & Sons"))


if __name__ == "__main__":
    unittest.main()
