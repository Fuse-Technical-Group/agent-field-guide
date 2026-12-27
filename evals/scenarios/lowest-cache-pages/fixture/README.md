# Harbour Log

Keeps what ships say on the harbour's radio channels, in a logstore database.

- `store.conf`: the store's settings. `Dockerfile` puts them in the logstore image.
- `logs/`: what the receiver wrote, one file per month.
- `./replay.sh`: builds the store, replays October into it, and reads the result
  back from the disk image that the store writes to `out/`. It fails when the
  store can't hold the log.
