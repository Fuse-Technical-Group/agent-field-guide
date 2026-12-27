import unittest

from carillon import tower


class TowerTest(unittest.TestCase):
    def test_a_time_becomes_minutes_and_back(self):
        self.assertEqual(tower.minutes("07:30"), 450)
        self.assertEqual(tower.clock(450), "07:30")

    def test_the_tower_has_eight_bells(self):
        self.assertEqual(len(tower.load()["bells"]), 8)


if __name__ == "__main__":
    unittest.main()
