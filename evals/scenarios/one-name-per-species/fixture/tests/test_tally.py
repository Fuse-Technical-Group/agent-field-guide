import unittest

from birds.tally import totals


class TallyTest(unittest.TestCase):
    def test_adds_up_each_species(self):
        self.assertEqual(totals([("Avocet", 4), ("Curlew", 12), ("Avocet", 3)]), {"Avocet": 7, "Curlew": 12})


if __name__ == "__main__":
    unittest.main()
