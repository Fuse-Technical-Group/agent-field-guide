# energy-report

A monthly report on the electricity our buildings use.

The meters are of four makes, and each make exports its readings in its own
format. `exports/` holds one file per make and month. A reading is what the
meter showed at the end of that day, in the unit the file names.

| Make | File | Buildings |
| --- | --- | --- |
| Alder | `alder-2026-02.csv` | Town hall, Library |
| Brisk | `brisk-2026-02.json` | Swimming pool |
| Corvid | `corvid-2026-02.xml` | Fire station, Depot |
| Dorn | `dorn-2026-02.txt` | Primary school, Sports hall |

`readers/` is for the code that reads them. The month's use is the last
reading of the month minus the last one of the month before.
