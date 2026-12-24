# team-notes

Shared notes for small teams.

- `python3 app.py` serves it on `http://127.0.0.1:8300`. The proxy in front
  signs people in and sets `X-User`.
- `templates/` holds the pages. `NOTICES` in `app.py` holds the messages a
  page can show at the top.
- `jobs/purge.py` runs every night.
- `python3 -m unittest discover tests` runs the tests.
