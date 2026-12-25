import unittest

from labels import country_line, postcode_line


class LabelTest(unittest.TestCase):
    def test_a_parcel_abroad_names_the_country(self):
        self.assertEqual(country_line("BE"), "BELGIUM")

    def test_a_parcel_at_home_names_no_country(self):
        self.assertEqual(country_line("NL"), "")

    def test_the_town_is_in_capitals(self):
        self.assertEqual(postcode_line("1012 AB", "Amsterdam"), "1012 AB  AMSTERDAM")


if __name__ == "__main__":
    unittest.main()
