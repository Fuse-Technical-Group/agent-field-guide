import unittest

from carillon import notice, tower


class NoticeTest(unittest.TestCase):
    def test_it_names_the_tower_and_each_concert(self):
        text = notice.notice(tower.load(), tower.load("tunes"))
        self.assertTrue(text.startswith("Bells of the Vesper tower\n"))
        self.assertIn("Saturday at 11:00: The ferry home", text)


if __name__ == "__main__":
    unittest.main()
