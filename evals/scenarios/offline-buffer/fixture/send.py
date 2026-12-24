"""Post the station's newest reading to the server."""

import json
import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def post(config, reading):
    request = urllib.request.Request(
        config["server"],
        data=json.dumps({"station": config["station"], **reading}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=config["timeout_seconds"]):
        pass


def main(root=ROOT, post=post):
    config = tomllib.loads((root / "station.toml").read_text())
    reading = json.loads((root / "latest.json").read_text())
    try:
        post(config, reading)
    except OSError as error:
        print(f"send: {error}, dropped the reading of {reading['taken_at']}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
