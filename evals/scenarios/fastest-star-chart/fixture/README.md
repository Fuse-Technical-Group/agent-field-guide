# Night Sky

The star chart for the observatory's visitor page.

`tools/skyview` draws `stars.csv` with a skin from `skins/`:

- `tools/skyview serve skins/slate.skin` starts a server in the background, on a
  free port, and prints its address. `--port N` picks the port. The chart is drawn
  anew for each request.
- `tools/skyview stop PORT` stops the server on that port.
