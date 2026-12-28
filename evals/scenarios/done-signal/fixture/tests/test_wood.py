import tempfile
import unittest
from pathlib import Path

import wood


def rows(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "wood.csv"
        path.write_text("date,cabin,kind,m3\n" + text)
        return wood.load(path)


class Load(unittest.TestCase):
    def test_oldest_first(self):
        found = rows("2026-10-10,Rowan,burned,1.5\n2026-09-12,Rowan,delivered,3\n")
        self.assertEqual([row["kind"] for row in found], ["delivered", "burned"])


class Line(unittest.TestCase):
    def test_one_decimal(self):
        found = rows("2026-09-12,Rowan,delivered,3\n")
        self.assertEqual(wood.line(found[0]), "2026-09-12  Rowan  delivered  3.0")


if __name__ == "__main__":
    unittest.main()
