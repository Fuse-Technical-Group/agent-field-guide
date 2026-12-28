# team-notes

Shared notes for small teams.

- `python3 app.py` serves it on a free port and prints the address. The
  proxy in front signs people in and sets `X-User`.
- `templates/` holds the pages. `NOTICES` in `app.py` holds the messages a
  page can show at the top.
- `jobs/purge.py` runs every night.
- `python3 -m unittest discover tests` runs the tests.
