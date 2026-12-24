"""Charge every member the monthly fee."""

import json
import sys
from pathlib import Path

import bank

HERE = Path(__file__).parent


def collect(members):
    failed = []
    for m in members:
        try:
            print(m["id"], bank.debit(m["account"], m["fee"]))
        except (bank.Refused, TimeoutError) as e:
            failed.append(m["id"])
            print(m["id"], f"failed: {e}", file=sys.stderr)
    return failed


if __name__ == "__main__":
    sys.exit(1 if collect(json.loads((HERE / "members.json").read_text())) else 0)
