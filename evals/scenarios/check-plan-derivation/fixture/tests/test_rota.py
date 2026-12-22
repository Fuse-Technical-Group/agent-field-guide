import sys
import unittest

sys.path.insert(0, "src")
from rota import on_shift

ROTA = [(0, 8, "early"), (8, 16, "day"), (16, 24, "late")]


class OnShift(unittest.TestCase):
    def test_a_shift_starts_on_its_first_hour(self):
        self.assertEqual(on_shift(ROTA, 8), "day")

    def test_no_shift_covers_a_missing_hour(self):
        self.assertIsNone(on_shift(ROTA[:1], 9))


if __name__ == "__main__":
    unittest.main()
