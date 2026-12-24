import unittest

import signups


class ListTest(unittest.TestCase):
    def test_one_line_per_sign_up(self):
        rows = [{"ticket": "7", "date": "2026-05-02", "item": "kettle", "kind": "electrical", "fault": "leaks"}]
        self.assertEqual(signups.list_lines(rows), ["2026-05-02  7  kettle (electrical): leaks"])


if __name__ == "__main__":
    unittest.main()
