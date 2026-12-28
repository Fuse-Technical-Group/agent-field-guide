import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import shelf


class Shelf(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        data = Path(folder.name)
        (data / "games.csv").write_text("game,min_players,max_players,minutes\nPebbles,2,4,30\nAcorn,1,6,55\n")
        (data / "plays.csv").write_text("day,game\n2026-02-01,Acorn\n2026-03-08,Pebbles\n2026-01-11,Pebbles\n")
        patch = mock.patch.object(shelf, "DATA", data)
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_last_day_counts(self):
        self.assertEqual(shelf.last_played(), {"Acorn": "2026-02-01", "Pebbles": "2026-03-08"})

    def test_the_list_is_in_alphabetical_order(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            shelf.show_all()
        self.assertEqual([line.split() for line in out.getvalue().splitlines()],
                         [["Acorn", "1-6", "2026-02-01"], ["Pebbles", "2-4", "2026-03-08"]])


if __name__ == "__main__":
    unittest.main()
