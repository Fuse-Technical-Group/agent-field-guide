"""Print today's tides for a harbour."""

import argparse
import json
from pathlib import Path

import httpx
from rich.console import Console
from rich.table import Table

API = "https://api.harbour-board.example/v2/tides"


def fetch(harbour, client=None):
    client = client or httpx.Client(timeout=10)
    answer = client.get(API, params={"harbour": harbour})
    answer.raise_for_status()
    return answer.json()["tides"]


def table(harbour, tides):
    out = Table(title=f"Tides at {harbour}")
    for column in ("Time", "Tide", "Metres"):
        out.add_column(column)
    for t in tides:
        out.add_row(t["time"], t["kind"], f"{t['metres']:.1f}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("harbour")
    ap.add_argument("--file", type=Path, help="read a saved answer instead of the API")
    args = ap.parse_args(argv)
    tides = json.loads(args.file.read_text())["tides"] if args.file else fetch(args.harbour)
    Console().print(table(args.harbour, tides))


if __name__ == "__main__":
    main()
