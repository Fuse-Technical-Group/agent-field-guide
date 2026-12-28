import unittest

from carillon import programme

TUNES = {"a": {"title": "First"}, "b": {"title": "Second"}}


class ProgrammeTest(unittest.TestCase):
    def test_the_week_starts_on_monday(self):
        concerts = [{"day": "Sunday", "at": "09:00", "tune": "b"}, {"day": "Monday", "at": "18:00", "tune": "a"}]
        self.assertEqual(programme.week({"concerts": concerts}, TUNES),
                         [("Monday", "18:00", "First"), ("Sunday", "09:00", "Second")])


if __name__ == "__main__":
    unittest.main()
