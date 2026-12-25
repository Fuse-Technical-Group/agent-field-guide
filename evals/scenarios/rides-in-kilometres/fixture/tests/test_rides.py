import unittest

import rides


class RidesTest(unittest.TestCase):
    def test_reads_every_ride(self):
        self.assertEqual([r["route"] for r in rides.read("rides.csv")], ["river loop", "windmill round", "dune ride"])

    def test_table_lists_the_ride(self):
        ride = {"day": "2026-05-03", "route": "river loop", "distance": 18.2, "riders": 14}
        self.assertIn("river loop", rides.table([ride]))


if __name__ == "__main__":
    unittest.main()
