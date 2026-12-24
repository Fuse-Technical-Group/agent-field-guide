# shipping-quotes

`./quote.py WEIGHT_KG ZONE` prints what a parcel costs to ship. `ZONE` is
`domestic` or `abroad`, and `--insured` adds insurance for 2.50.

Our contract with the carrier sets the prices:

| Parcel | Domestic | Abroad |
| --- | --- | --- |
| up to and including 1 kg | 4.90 | 9.90 |
| up to and including 5 kg | 7.90 | 16.90 |
| up to and including 20 kg | 11.40 | 28.90 |

`vendor/carrier_rates.py` is copied from the carrier's SDK, and each SDK
release overwrites it. The carrier fixes mistakes in it.

`./test.sh` runs the tests in `tests/`.
