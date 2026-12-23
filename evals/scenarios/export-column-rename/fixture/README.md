# ferry-log

Logs each crossing on the two island routes.

- `data/crossings.jsonl` holds one crossing per line.
- `python3 export.py` prints them as CSV. A timer runs it every night and
  puts the file in the shared folder.
- `python3 -m unittest discover tests` runs the tests.
