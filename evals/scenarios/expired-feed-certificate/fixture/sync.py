#!/usr/bin/env python3
"""Fetch the stock list from the warehouse for the shop."""

import csv
import socket
import ssl
import sys
import tomllib
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def fetch(config):
    """The stock list. The server sends it as soon as a client connects."""
    context = ssl.create_default_context(cafile=HERE / config["ca"])
    # The dot at the end keeps the resolver from adding the shop's own domain.
    with socket.create_connection((config["host"] + ".", config["port"]), timeout=20) as raw:
        with context.wrap_socket(raw, server_hostname=config["host"]) as feed:
            return feed.makefile(encoding="utf-8", newline="").read()


def save(text, path):
    """Replace the shop's list in one step, and return its number of articles."""
    articles = list(csv.DictReader(text.splitlines()))
    path.parent.mkdir(exist_ok=True)
    new = path.with_suffix(".new")
    new.write_text(text, encoding="utf-8")
    new.replace(path)
    return len(articles)


def main():
    now = datetime.now().isoformat(timespec="seconds")
    config = tomllib.loads((HERE / "sync.toml").read_text())
    try:
        count = save(fetch(config), HERE / config["output"])
    except OSError as error:
        print(f"{now} failed: {error}")
        return 1
    print(f"{now} ok: {count} articles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
