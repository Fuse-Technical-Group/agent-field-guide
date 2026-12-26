import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import app


class OrdersTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, app, "ORDERS", app.ORDERS)
        copy = Path(folder.name) / "orders.json"
        copy.write_text(app.ORDERS.read_text())
        app.ORDERS = copy

    def test_people_see_their_own_orders(self):
        page = app.orders_page("ada")
        self.assertIn("Assam", page)
        self.assertNotIn("Peppermint", page)

    def test_an_order_that_was_sent_stays(self):
        self.assertEqual(app.cancel("ada", 1), "too-late")
        self.assertEqual(app.cancel("ada", 3), "cancelled")


if __name__ == "__main__":
    unittest.main()
