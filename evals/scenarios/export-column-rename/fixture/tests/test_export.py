import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from export import crossings, write_csv


class Export(unittest.TestCase):
    def test_writes_one_line_per_crossing(self):
        out = io.StringIO()
        write_csv([{"ferry": "Terna", "route": "north", "ts": 1796713200, "vehicles": 12, "passengers": 41}], out)
        self.assertEqual(out.getvalue().splitlines(),
                         ["ferry,route,ts,vehicles,passengers", "Terna,north,1796713200,12,41"])

    def test_the_oldest_crossing_comes_first(self):
        times = [row["ts"] for row in crossings()]
        self.assertEqual(times, sorted(times))


if __name__ == "__main__":
    unittest.main()
