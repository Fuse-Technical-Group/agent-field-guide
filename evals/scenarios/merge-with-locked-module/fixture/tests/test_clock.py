import unittest
from datetime import time

from climate.clock import is_day, is_night


class ClockTest(unittest.TestCase):
    def test_late_evening_is_night(self):
        self.assertTrue(is_night(time(23, 30)))

    def test_after_midnight_is_night(self):
        self.assertTrue(is_night(time(2, 0)))

    def test_noon_is_day(self):
        self.assertTrue(is_day(time(12, 0)))

    def test_the_day_starts_at_6(self):
        self.assertTrue(is_day(time(6, 0)))


if __name__ == "__main__":
    unittest.main()
