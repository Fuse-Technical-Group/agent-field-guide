import unittest

from signups import by_voice, line


class SignupsTest(unittest.TestCase):
    def test_voices_run_from_high_to_low(self):
        singers = [{"name": "B", "voice": "bass"}, {"name": "A", "voice": "soprano"}]
        self.assertEqual([s["name"] for s in by_voice(singers)], ["A", "B"])

    def test_a_line_starts_with_the_voice(self):
        self.assertTrue(line({"name": "A", "voice": "alto", "phone": "1"}).startswith("alto "))
