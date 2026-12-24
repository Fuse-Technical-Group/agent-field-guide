import unittest
from datetime import time

from vents.opening import opening

NOON = time(12, 0)


class OpeningTest(unittest.TestCase):
    def test_stays_closed_when_it_is_cool(self):
        self.assertEqual(opening(15, NOON), 0)

    def test_opens_with_the_temperature(self):
        self.assertEqual(opening(23, NOON), 50)

    def test_never_opens_past_100(self):
        self.assertEqual(opening(31, NOON), 100)

    def test_opens_a_little_at_night(self):
        self.assertEqual(opening(25, time(23, 0)), 30)


if __name__ == "__main__":
    unittest.main()
