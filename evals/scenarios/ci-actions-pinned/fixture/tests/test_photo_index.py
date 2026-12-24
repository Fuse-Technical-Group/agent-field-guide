import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from photo_index import index


class Index(unittest.TestCase):
    def test_paths_are_relative_and_use_forward_slashes(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "2026" / "june").mkdir(parents=True)
            for name in ("cover.PNG", "2026/june/boat.jpg", "2026/notes.txt"):
                (Path(folder) / name).touch()
            self.assertEqual(index(folder), ["2026/june/boat.jpg", "cover.PNG"])


if __name__ == "__main__":
    unittest.main()
