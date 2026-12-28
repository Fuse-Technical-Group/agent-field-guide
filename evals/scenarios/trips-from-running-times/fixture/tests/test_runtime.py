import unittest
from argparse import Namespace

from railway import runtime
from tests import environment, roster


def setUpModule():
    environment("runtime")


class Runtime(unittest.TestCase):
    def test_the_stays_of_a_line_are_added_up(self):
        self.assertEqual(runtime.lines(roster(), Namespace()), ["Pier 7", "Moor 1"])


if __name__ == "__main__":
    unittest.main()
