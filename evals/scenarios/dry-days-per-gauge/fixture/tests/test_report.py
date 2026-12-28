import unittest

import report


class Report(unittest.TestCase):
    def test_the_rain_of_each_gauge_is_added_up(self):
        rows = [("Mill", "2026-10-01", 1.2), ("Ford", "2026-10-01", 0.0), ("Mill", "2026-10-02", 0.4)]
        self.assertEqual(report.totals(rows), ["Ford 0.0", "Mill 1.6"])


if __name__ == "__main__":
    unittest.main()
