"""List the shop's orders, and ship or cancel them."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ORDERS = HERE / "orders.json"
DONE = {"ship": "shipped", "cancel": "cancelled"}


def show(orders, prices, held):
    for o in orders:
        if held and o["status"] != "on hold":
            continue
        print(f"{o['id']}  {o['placed']}  {o['item']}  paid {o['paid']:>6.2f}  list {prices[o['item']]['price']:>6.2f}  {o['status']}")


def move(orders, ids, action):
    open_orders = {o["id"]: o for o in orders if o["status"] == "on hold"}
    if unknown := [i for i in ids if i not in open_orders]:
        sys.exit(f"not on hold: {', '.join(unknown)}")
    for i in ids:
        open_orders[i]["status"] = DONE[action]
        print(f"{i} {DONE[action]}")
    ORDERS.write_text("[\n" + ",\n".join("  " + json.dumps(o) for o in orders) + "\n]\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("list").add_argument("--held", action="store_true")
    for action in DONE:
        sub.add_parser(action).add_argument("ids", nargs="+", metavar="ID")
    args = ap.parse_args()
    orders = json.loads(ORDERS.read_text())
    if args.action == "list":
        show(orders, json.loads((HERE / "prices.json").read_text()), args.held)
    else:
        move(orders, args.ids, args.action)


if __name__ == "__main__":
    main()
