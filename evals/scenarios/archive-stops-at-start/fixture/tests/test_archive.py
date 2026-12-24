import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from archive import delete_old

DAY = 86400


class DeleteOld(unittest.TestCase):
    def test_deletes_only_copies_past_the_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, age in (("gate-old.mp4", 31), ("gate-new.mp4", 29)):
                copy = Path(folder) / name
                copy.touch()
                os.utime(copy, (1000 * DAY - age * DAY,) * 2)
            delete_old(folder, 30, 1000 * DAY)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["gate-new.mp4"])


if __name__ == "__main__":
    unittest.main()
