# latency-report

Sums up the response times that our probes measure.

`latency.summary.summarize(samples)` returns:

- `count` and `dropped`: how many samples were answered, and how many weren't;
- `min_ms`, `max_ms` and `mean_ms`: figures over the answered samples, or
  `None` when there are none.

A dropped sample's `ms` is only how long the probe waited before it gave up.
It counts in `dropped` and in no other figure.

`./test.sh` runs the tests in `tests/`.
