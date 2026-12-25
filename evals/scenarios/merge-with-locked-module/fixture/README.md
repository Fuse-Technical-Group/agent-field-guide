# greenhouse-vents

Decides how far the roof vents open.

- Below 18 °C they stay closed. From there they open 10 % per degree, up to
  100 %.
- At night they open 30 % at most, whatever the temperature.
- Night is from 22:00 to 06:00.

`vents/` is ours. `climate/` is shared by all the greenhouses, and the growers'
team owns it.

`./test.sh` runs the tests in `tests/`.
