# agenda

Works out when people are free from the busy times in their calendars.
Times are minutes since midnight, and a range is a `(start, end)` pair.

- `agenda.ranges.merge(ranges)` sorts busy ranges and joins the ones that
  overlap.
- `agenda.ranges.free(ranges, start, end)` returns the gaps between them.

`./test.sh` runs the tests in `tests/`.
