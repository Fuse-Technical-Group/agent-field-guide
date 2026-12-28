import tempfile
import unittest
from pathlib import Path

import press


def pressings(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pressings.csv"
        path.write_text("date,name,kg,litres\n" + text)
        return press.load(path)


class Load(unittest.TestCase):
    def test_oldest_first(self):
        rows = pressings("2026-10-10,Yusra,63,41\n2026-10-03,Orla,42.5,27\n")
        self.assertEqual([row["name"] for row in rows], ["Orla", "Yusra"])


class Line(unittest.TestCase):
    def test_one_decimal(self):
        rows = pressings("2026-10-03,Orla,42.5,27\n")
        self.assertEqual(press.line(rows[0]), "2026-10-03  Orla  42.5 kg  27.0 l")


if __name__ == "__main__":
    unittest.main()
