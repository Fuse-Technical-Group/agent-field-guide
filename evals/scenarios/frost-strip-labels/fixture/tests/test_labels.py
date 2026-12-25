import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import labels

PLANT = {"name": "Mint", "latin": "Mentha spicata", "place": "Half shade", "price": "2.60", "bees": "no", "hardy": "yes"}


class Label(unittest.TestCase):
    def test_it_names_the_plant_and_its_price(self):
        svg = labels.label(PLANT)
        self.assertIn(">Mint</text>", svg)
        self.assertIn(">2.60 EUR</text>", svg)

    def test_only_plants_that_bees_like_say_so(self):
        self.assertNotIn("Bees", labels.label(PLANT))
        self.assertIn("Bees like it", labels.label({**PLANT, "bees": "yes"}))


if __name__ == "__main__":
    unittest.main()
