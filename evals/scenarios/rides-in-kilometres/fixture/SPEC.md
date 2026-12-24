# Specification

## Ride report §spec:ride-report

*Status: complete*

`rides.py` lists the rides, oldest first: the day, the route, the distance in
miles and the number of riders. It prints a table, or with `--json` a list of
objects with `day`, `route`, `distance` and `riders`.

**Why:** one command serves the members and the website (see §req:readers).

## Bike computer file §spec:computer-file

*Status: complete*

The bike computer adds a line to `rides.csv` after each ride. The log reads the
file and never writes it.

**Why:** the computer replaces the file at each sync, so an edit would be lost.
