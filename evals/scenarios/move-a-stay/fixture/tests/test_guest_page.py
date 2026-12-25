import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app
import bookings


class GuestPage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        copy = Path(folder.name) / "bookings.json"
        copy.write_text(bookings.DATA.read_text())
        patch = mock.patch.object(bookings, "DATA", copy)
        patch.start()
        self.addCleanup(patch.stop)

    def test_guests_see_only_their_own(self):
        page = app.guest_page("k7m2")
        self.assertIn("2027-04-09 to 2027-04-12", page)
        self.assertNotIn("2027-04-16", page)

    def test_a_guest_without_any_is_told(self):
        self.assertIn("No stays planned", app.guest_page("none"))

    def test_cancelling_takes_it_off_the_page(self):
        self.assertTrue(bookings.cancel("b-201", date(2027, 4, 1)))
        self.assertNotIn("2027-04-09", app.guest_page("k7m2"))

    def test_one_that_has_started_stays(self):
        self.assertFalse(bookings.cancel("b-201", date(2027, 4, 10)))


if __name__ == "__main__":
    unittest.main()
