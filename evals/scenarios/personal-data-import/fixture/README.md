# parcel-labels

Prints the address labels for the shop's parcels.

`./labels.py orders.csv` reads an export of the shop's orders and prints one
label per order, ready for the label printer. The export's first line names
the columns: order, name, email, street, postcode, town and country.

`./test.sh` runs the tests in `tests/`.
