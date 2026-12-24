import unittest
from datetime import time

from lamps.schedule import is_on


class ScheduleTest(unittest.TestCase):
    def test_on_in_the_evening_and_the_early_morning(self):
        self.assertTrue(is_on(time(18), time(6), time(22)))
        self.assertTrue(is_on(time(18), time(6), time(5, 59)))

    def test_off_in_the_day(self):
        self.assertFalse(is_on(time(18), time(6), time(12)))


if __name__ == "__main__":
    unittest.main()
