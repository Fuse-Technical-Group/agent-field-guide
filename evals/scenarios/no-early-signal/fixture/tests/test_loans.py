import tempfile
import unittest
from pathlib import Path

import loans


def rows(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "loans.csv"
        path.write_text("date,item,member,due,returned\n" + text)
        return loans.load(path)


class Load(unittest.TestCase):
    def test_oldest_first(self):
        found = rows("2026-10-10,saw,M-2,2026-10-24,\n2026-09-12,drill,M-1,2026-09-26,2026-09-26\n")
        self.assertEqual([loan["item"] for loan in found], ["drill", "saw"])


class Line(unittest.TestCase):
    def test_date_item_and_member(self):
        found = rows("2026-09-12,drill,M-1,2026-09-26,\n")
        self.assertEqual(loans.line(found[0]), "2026-09-12  drill  M-1")


if __name__ == "__main__":
    unittest.main()
