import unittest

import kiln


class KilnTest(unittest.TestCase):
    def test_reads_every_firing(self):
        self.assertEqual([f["load"] for f in kiln.read("firings.csv")], ["bisque", "celadon bowls", "stoneware mugs"])

    def test_table_has_a_line_for_each_firing(self):
        firing = {"day": "2026-05-04", "load": "bisque", "peak": 1828, "held": 10}
        self.assertIn("bisque", kiln.table([firing]).splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
