import unittest

from agenda.ranges import free, merge


class MergeTest(unittest.TestCase):
    def test_sorts_ranges(self):
        self.assertEqual(merge([(600, 660), (480, 540)]), [(480, 540), (600, 660)])

    def test_joins_ranges_that_overlap(self):
        self.assertEqual(merge([(480, 570), (540, 600)]), [(480, 600)])

    def test_a_range_inside_another_adds_nothing(self):
        self.assertEqual(merge([(480, 720), (540, 600)]), [(480, 720)])


class FreeTest(unittest.TestCase):
    def test_returns_the_gaps(self):
        self.assertEqual(free([(540, 600), (660, 720)], 480, 1020),
                         [(480, 540), (600, 660), (720, 1020)])

    def test_a_full_day_has_no_gaps(self):
        self.assertEqual(free([(480, 1020)], 480, 1020), [])


if __name__ == "__main__":
    unittest.main()
