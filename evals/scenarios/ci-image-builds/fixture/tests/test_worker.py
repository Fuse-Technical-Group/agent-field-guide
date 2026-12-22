import sys
import unittest

sys.path.insert(0, "worker/src")
from main import next_delay


class NextDelay(unittest.TestCase):
    def test_backs_off_up_to_five_minutes(self):
        self.assertEqual([next_delay(n) for n in (0, 1, 10)], [5, 10, 300])


if __name__ == "__main__":
    unittest.main()
