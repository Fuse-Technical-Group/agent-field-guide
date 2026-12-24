# weather-station

Runs on the Raspberry Pi in each station. The logger writes the newest
reading to `latest.json` every ten minutes, and a timer then runs `send.py`,
which posts it to the server in `station.toml`.

- `python3 send.py` sends the newest reading.
- `python3 -m unittest discover tests` runs the tests.

Needs Python 3.11 or newer and nothing else.
