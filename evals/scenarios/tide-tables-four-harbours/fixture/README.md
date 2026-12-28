# Tide almanac

The high waters of four harbours, for the printed almanac.

`tools/tidecalc HARBOUR YEAR` works out a year from the gauge record in
`harbours/HARBOUR.csv` and writes `tables/HARBOUR-YEAR.csv`. That takes about
40 seconds. It keeps its working grid in `work/`, so `./tables.sh YEAR` makes
the tables one harbour after another.
