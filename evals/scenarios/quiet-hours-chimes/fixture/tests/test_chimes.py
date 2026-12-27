import unittest

from carillon import chimes


class ChimesTest(unittest.TestCase):
    def test_the_hours_strike_one_to_twelve(self):
        self.assertEqual([chimes.strokes(h) for h in (0, 1, 12, 13, 23)], [12, 1, 12, 1, 11])

    def test_every_hour_strikes(self):
        hours = [minute for minute, kind, _ in chimes.day() if kind == "hour"]
        self.assertEqual(hours, [h * 60 for h in range(24)])


if __name__ == "__main__":
    unittest.main()
