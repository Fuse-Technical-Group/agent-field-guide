import unittest

import rota


class ShowTest(unittest.TestCase):
    def test_one_line_per_day(self):
        days = [{"date": "2026-06-01", "plot": "4"}, {"date": "2026-06-03", "plot": "11"}]
        self.assertEqual(rota.show(days), "2026-06-01  plot 4\n2026-06-03  plot 11")


if __name__ == "__main__":
    unittest.main()
