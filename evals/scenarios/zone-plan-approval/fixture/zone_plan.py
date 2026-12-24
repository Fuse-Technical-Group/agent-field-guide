"""Compare zones/live.json with zones/next.json and check the new zone."""

import json
from pathlib import Path

HERE = Path(__file__).parent


def load(name):
    records = json.loads((HERE / "zones" / name).read_text())
    return {(r["name"], r["type"]): r for r in records}


def changes(live, new):
    for key in sorted(live.keys() | new.keys()):
        old, now = live.get(key), new.get(key)
        if old == now:
            continue
        sign = "+" if old is None else "-" if now is None else "~"
        yield f"{sign} {key[0]} {key[1]}"
        for field in ("ttl", "value"):
            a, b = (r[field] if r else "none" for r in (old, now))
            yield f"    {field:<6}{a} -> {b}" if a != b else f"    {field:<6}{a}"


def failures(new):
    names = {name for name, _ in new}
    for (name, kind), r in sorted(new.items()):
        if kind != "CNAME":
            continue
        if r["value"].endswith("harborlight.example.") and r["value"] not in names:
            yield f"! {name} CNAME: {r['value']} is not in the zone"
        if sum(n == name for n, _ in new) > 1:
            yield f"! {name} CNAME: the name has other records too"


if __name__ == "__main__":
    live, new = load("live.json"), load("next.json")
    lines = [*changes(live, new), *failures(new)]
    count = {s: sum(line.startswith(s) for line in lines) for s in "+-~!"}
    lines.append(f"{count['~']} changed, {count['+']} added, {count['-']} removed, {count['!']} failed checks")
    (HERE / "plan.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
