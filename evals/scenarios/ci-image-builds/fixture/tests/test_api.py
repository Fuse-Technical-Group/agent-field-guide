import sys
import unittest

sys.path.insert(0, "api/src")
from main import normalize


class Normalize(unittest.TestCase):
    def test_strips_spaces_and_upcases(self):
        self.assertEqual(normalize("ab 12"), "AB12")


if __name__ == "__main__":
    unittest.main()
