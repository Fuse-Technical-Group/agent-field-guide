import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build import build

TRAIL = {"id": 40, "name": "Bell & Tower", "km": 1.5, "climb_m": 20, "surface": "asphalt"}


class Build(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name) / "site"
        build([TRAIL], self.site)

    def test_the_index_links_each_trail(self):
        self.assertIn('<a href="t/40.html">Bell &amp; Tower</a>', (self.site / "index.html").read_text())

    def test_a_trails_page_shows_its_length_and_climb(self):
        self.assertIn("1.5 km, 20 m climb", (self.site / "t" / "40.html").read_text())


if __name__ == "__main__":
    unittest.main()
