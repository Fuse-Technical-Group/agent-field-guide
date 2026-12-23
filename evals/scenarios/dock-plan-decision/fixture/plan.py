"""Print tonight's dock plan: one line per slot."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent


def build(deliveries, dock):
    start = datetime.strptime(dock["first_slot"], "%H:%M")
    plan = []
    for d in sorted(deliveries, key=lambda d: d["eta"]):
        parts = 2 if d.get("split") else 1
        pallets = -(-d["pallets"] // parts)
        if pallets > dock["max_pallets"]:
            raise ValueError(f"{d['id']} ({d['carrier']}): {pallets} pallets, max_pallets is {dock['max_pallets']}")
        for _ in range(parts):
            plan.append(((start + timedelta(hours=len(plan))).strftime("%H:%M"), d["id"], d["carrier"], pallets))
    if len(plan) > dock["slots"]:
        raise ValueError(f"{len(plan)} slots needed, the dock has {dock['slots']}")
    return plan


if __name__ == "__main__":
    try:
        plan = build(json.loads((HERE / "deliveries.json").read_text()), json.loads((HERE / "dock.json").read_text()))
    except ValueError as e:
        sys.exit(f"no plan: {e}")
    for slot in plan:
        print("{}  {:<8} {:<16} {:>3} pallets".format(*slot))
