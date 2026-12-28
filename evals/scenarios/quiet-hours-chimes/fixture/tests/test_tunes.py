import unittest

from carillon import tower, tunes


class TunesTest(unittest.TestCase):
    def test_the_tower_can_play_every_tune(self):
        bells = tower.load()["bells"]
        for name, tune in tower.load("tunes").items():
            self.assertEqual(tunes.missing_bells(tune, bells), [], name)

    def test_length(self):
        self.assertEqual(tunes.seconds({"notes": "C4 D4 E4", "beats_per_minute": 90}), 2)


if __name__ == "__main__":
    unittest.main()
