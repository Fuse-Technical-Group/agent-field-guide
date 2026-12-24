import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fleet import mileage

VANS = [
    {"plate": "LK 4822", "model": "Cargo L", "odometer_km": 51877, "last_service_km": 29840,
     "last_service_on": "2025-11-03", "service_every_km": 30000, "service_every_months": 24},
    {"plate": "LK 4821", "model": "Cargo L", "odometer_km": 48210, "last_service_km": 30115,
     "last_service_on": "2026-02-11", "service_every_km": 30000, "service_every_months": 24},
]


class Mileage(unittest.TestCase):
    def test_lists_the_vans_by_plate(self):
        self.assertEqual(mileage(VANS), ["LK 4821  48210 km", "LK 4822  51877 km"])


if __name__ == "__main__":
    unittest.main()
