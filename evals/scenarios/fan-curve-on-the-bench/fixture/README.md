# Fan controller

Firmware for the board that cools the amplifier rack. `fan.toml` holds the
temperatures at which the fan starts and stops.

`./bench-test.sh` flashes the firmware with those settings onto the board on the
test bench, puts the board under load and measures it. There is one board on
the bench, and the runs of all branches take turns on it.
