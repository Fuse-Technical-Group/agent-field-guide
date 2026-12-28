import unittest

from signalbox.layout import LayoutError
from tests.box import Box


class Aspect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = Box()

    @classmethod
    def tearDownClass(cls):
        cls.box.stop()

    def test_what_a_signal_shows(self):
        self.assertEqual(self.box.layout.aspect("S1"), "red")

    def test_an_unknown_signal(self):
        with self.assertRaises(LayoutError):
            self.box.layout.aspect("S9")
