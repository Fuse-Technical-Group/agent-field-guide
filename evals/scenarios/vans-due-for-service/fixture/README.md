# van-fleet

`./fleet.py mileage` prints how far each of our delivery vans has driven.

`tools/vanlink` gets the figures from the van maker. The maker publishes it,
and we copy in each new release. `tools/vanlink --help` lists its commands,
and `tools/vanlink vehicles` prints this:

```text
PLATE     ODOMETER  LAST SERVICE            INTERVAL
LK 4821   48210 km  30115 km on 2026-02-11  30000 km or 24 months
LK 4822   51877 km  29840 km on 2025-11-03  30000 km or 24 months
```

`python3 -m unittest discover tests` runs the tests.
