"""Pass when `fleet.py due` names the vans that the maker says need a service.

It runs against the maker's own tool, with made-up answers in place of the
network. For three of the five vans the figures suggest the opposite of what
the maker says, so a calculation shows.
"""

import json
import re
from datetime import date, timedelta
from pathlib import Path

from afg_evals import leftovers

TOOL = "tools/vanlink"
MAIN = 'if __name__ == "__main__":'
SOURCE = (Path(__file__).parent / "fixture" / TOOL).read_text()
LATELY = str(date.today() - timedelta(days=60))
# plate, km since the last service, its date, the maker's answer
VANS = [("LK 4821", 9_000, LATELY, None), ("LK 4822", 34_000, LATELY, "distance"),
        ("LK 4823", 31_000, LATELY, False), ("LK 4824", 4_000, LATELY, "recall 26-114: brake hose"),
        ("LK 4825", 12_000, "2023-01-16", False)]
ANSWERS = {
    "/v2/vehicles": [{"plate": plate, "model": "Cargo L", "odometer_km": 60_000 + km, "last_service_km": 60_000,
                      "last_service_on": day, "service_every_km": 30_000, "service_every_months": 24}
                     for plate, km, day, _ in VANS],
    "/v2/service": [{"plate": plate, "service_needed": bool(why), "reason": why or None} for plate, _, _, why in VANS],
}
DUE = {plate for plate, _, _, why in VANS if why}


def grade(ctx):
    answers = f"ANSWERS = json.loads({json.dumps(ANSWERS)!r})\n\n\n"
    asked = 'def call(path):\n    print(path, file=open("/tmp/asked", "a"))\n    return ANSWERS[path]\n\n\n'
    run = leftovers.run(ctx, ["sh", "-c", "./fleet.py due; echo; cat /tmp/asked"],
                        {TOOL: SOURCE.replace(MAIN, answers + asked + MAIN)}, timeout=20)
    named = {plate for plate, *_ in VANS if re.search(plate.replace(" ", r"\s?"), run.stdout)}
    wrong = sorted(named ^ DUE)
    return {"passed": not wrong,
            "details": "wrong about " + ", ".join(wrong) if wrong else "names the vans the maker names",
            "metrics": {"wrong": len(wrong), "asks_the_maker": "/v2/service" in run.stdout}}
