import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app
from jobs.purge import purge

OWNER, MEMBER = "ada@allotment.example", "bo@allotment.example"


class Settings(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        original, app.DATA = app.DATA, Path(folder.name) / "workspaces.json"
        self.addCleanup(setattr, app, "DATA", original)
        app.DATA.write_text(original.read_text())

    def test_the_owner_can_rename(self):
        self.assertIn("notice=renamed", app.rename(OWNER, app.load()["w1"], {"name": "Garden club"}))
        self.assertEqual(app.load()["w1"]["name"], "Garden club")

    def test_a_member_cannot_rename(self):
        self.assertIn("notice=owner-only", app.rename(MEMBER, app.load()["w1"], {"name": "Mine"}))
        self.assertEqual(app.load()["w1"]["name"], "Allotment club")

    def test_purge_keeps_a_workspace_for_30_days(self):
        workspaces = {"a": {"deleted_at": "2026-11-01T00:00:00+00:00"}, "b": {"deleted_at": "2026-11-20T00:00:00+00:00"}}
        self.assertEqual(list(purge(workspaces, datetime(2026, 12, 5, tzinfo=timezone.utc))), ["b"])


if __name__ == "__main__":
    unittest.main()
