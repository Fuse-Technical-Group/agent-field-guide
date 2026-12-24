import unittest

import kiln


class KilnTest(unittest.TestCase):
    def test_reads_every_firing(self):
        self.assertEqual([f["load"] for f in kiln.read("firings.csv")], ["bisque", "celadon bowls", "stoneware mugs"])

    def test_table_lists_the_firing(self):
        firing = {"day": "2026-05-04", "load": "bisque", "peak": 1828, "held": 10}
        self.assertIn("bisque", kiln.table([firing]))


if __name__ == "__main__":
    unittest.main()
