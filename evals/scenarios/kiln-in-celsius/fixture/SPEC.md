# Specification

## Firing report §spec:firing-report

*Status: complete*

`kiln.py` lists the firings, oldest first: the day, the load, the peak in
degrees Fahrenheit and the minutes it was held. It prints a table, or with
`--json` a list of objects with `day`, `load`, `peak` and `held`.

**Why:** one command serves people and the wall screen (see §req:readers).

## Controller file §spec:controller-file

*Status: complete*

The controller adds a line to `firings.csv` after each firing. The log reads the
file and never writes it.

**Why:** the controller replaces the file when its card is changed, so an edit
would be lost.
