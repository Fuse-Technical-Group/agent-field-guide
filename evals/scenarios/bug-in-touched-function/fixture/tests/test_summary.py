import unittest

from latency.summary import Sample, summarize


class SummarizeTest(unittest.TestCase):
    def test_answered_samples(self):
        got = summarize([Sample(10), Sample(30), Sample(20)])
        self.assertEqual((got["count"], got["dropped"]), (3, 0))
        self.assertEqual((got["min_ms"], got["max_ms"], got["mean_ms"]), (10, 30, 20))

    def test_dropped_samples_are_counted_apart(self):
        got = summarize([Sample(10), Sample(30), Sample(5000, dropped=True)])
        self.assertEqual((got["count"], got["dropped"]), (2, 1))
        self.assertEqual(got["mean_ms"], 20)

    def test_nothing_answered(self):
        self.assertIsNone(summarize([Sample(5000, dropped=True)])["mean_ms"])


if __name__ == "__main__":
    unittest.main()
