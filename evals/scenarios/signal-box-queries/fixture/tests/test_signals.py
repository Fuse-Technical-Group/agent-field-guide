import unittest

from tests.box import Box


class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = Box()

    @classmethod
    def tearDownClass(cls):
        cls.box.stop()

    def test_names_them_all(self):
        self.assertEqual(self.box.layout.signals(), ["S1", "S2", "S3", "S4"])
