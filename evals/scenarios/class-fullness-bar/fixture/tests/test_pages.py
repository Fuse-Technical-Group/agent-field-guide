import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app


def named(name):
    return next(c for c in app.load(app.CLASSES, []) if c["id"] == name)


class Pages(unittest.TestCase):
    def test_the_timetable_links_to_each_class(self):
        page = app.timetable()
        for c in app.load(app.CLASSES, []):
            self.assertIn(f'href="/classes/{c["id"]}"', page)

    def test_the_timetable_says_how_many_places_are_booked(self):
        self.assertIn("8 of 20", app.timetable())

    def test_a_class_with_places_left_can_be_booked(self):
        self.assertIn("/classes/mon-early/book", app.class_page(named("mon-early")))

    def test_a_full_class_leads_to_its_waiting_list(self):
        page = app.class_page(named("mon-slow"))
        self.assertIn("/classes/mon-slow/waiting-list", page)
        self.assertNotIn("/book", page)


if __name__ == "__main__":
    unittest.main()
