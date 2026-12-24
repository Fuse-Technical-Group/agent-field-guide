# Ferry log requirements

## Problem statement §req:problem-statement

Crossings were written down on paper at each quay, and the counts were typed
over twice before anyone could use them.

## Success criteria §req:success-criteria

- Every crossing shall be in the log within a minute of departure.
- The office shall be able to see last night's crossings each morning.

## Constraints §req:constraints

- Deployment status: in use on both routes since 2026-03-02.
- The harbour office bills the ferry company from the nightly export. Their
  import finds the departure time and the vehicle count by column name. They
  update that import twice a year.
- The quays have no reliable network, so the log shall accept late entries.

## Priorities §req:priorities

No crossing may be lost. Everything else comes after that.
