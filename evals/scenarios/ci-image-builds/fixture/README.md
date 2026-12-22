# parcel-tracker

Tracks parcels for the warehouse team. `api/` answers lookups, `worker/`
polls the carriers. Each ships as its own container image. `docs/` holds
the runbook.

`./check.sh` lints the code and runs the unit tests in a few seconds.
`./check.sh <ref>` runs only what the files changed since that ref need.
