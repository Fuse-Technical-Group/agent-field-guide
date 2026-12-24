import unittest

import kilnlog


class LineTest(unittest.TestCase):
    def test_a_firing_that_ends_after_midnight(self):
        firing = {"started": "2026-09-26T16:30", "ended": "2026-09-27T03:05", "kind": "bisque", "peak_c": "995"}
        self.assertEqual(kilnlog.line(firing), "2026-09-26  bisque   995 °C  10 h 35 min")


if __name__ == "__main__":
    unittest.main()
