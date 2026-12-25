import unittest

from yarn.plan import balls


class PlanTest(unittest.TestCase):
    def test_counts_the_balls(self):
        self.assertEqual(balls(420, 105), 4)


if __name__ == "__main__":
    unittest.main()
