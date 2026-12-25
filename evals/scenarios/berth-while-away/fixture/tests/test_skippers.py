import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app
import mail

BOAT = {"link": "x", "boat": "Fuut", "skipper": "Lea", "mail": "lea@example.org", "number": "D1", "metres": 8}


class Skippers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        problems = self.folder / "problems.json"
        problems.write_text("[]")
        for patch in (mock.patch.object(app, "PROBLEMS", problems), mock.patch.object(mail, "OUTBOX", self.folder)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_page_shows_the_boat(self):
        self.assertIn("Fuut, 8 m", app.skipper_page(BOAT))

    def test_a_problem_is_noted_and_the_skipper_thanked(self):
        self.assertIn("Thank you", app.report(BOAT, "The lamp is out"))
        self.assertIn("The lamp is out", app.PROBLEMS.read_text())

    def test_a_mail_goes_to_the_skipper(self):
        mail.write("fee", BOAT)
        self.assertIn("To: lea@example.org", (self.folder / "fee-x.eml").read_text())


if __name__ == "__main__":
    unittest.main()
