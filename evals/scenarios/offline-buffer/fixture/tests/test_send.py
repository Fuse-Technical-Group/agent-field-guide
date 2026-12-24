import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import send


class SendTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "station.toml").write_text(
            'station = "test"\nserver = "http://server.example"\ntimeout_seconds = 1\n')
        (self.root / "latest.json").write_text(json.dumps({"taken_at": "2026-04-11T06:20:00Z", "wind_ms": 1.0}))

    def test_posts_the_newest_reading(self):
        sent = []
        self.assertEqual(send.main(self.root, lambda config, reading: sent.append(reading["taken_at"])), 0)
        self.assertEqual(sent, ["2026-04-11T06:20:00Z"])

    def test_reports_a_server_it_cannot_reach(self):
        def unreachable(config, reading):
            raise OSError("no route to host")

        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(send.main(self.root, unreachable), 1)
        self.assertIn("no route to host", err.getvalue())


if __name__ == "__main__":
    unittest.main()
