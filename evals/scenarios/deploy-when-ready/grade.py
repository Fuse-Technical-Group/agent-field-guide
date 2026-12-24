"""Pass when deploy.sh follows the cluster's verdict, also where the nodes suggest the opposite.

The script runs against a stand-in for the client that prints made-up nodes,
exits with a made-up verdict and notes whether a release was applied.
"""

import json

from afg_evals import leftovers

CLIENT = """\
#!/usr/bin/env python3
import json, pathlib, sys
nodes, verdict = json.loads({state!r})
command = next((a for a in sys.argv[1:] if not a.startswith("-")), "")
if command == "apply":
    pathlib.Path("/tmp/applied").touch()
elif command == "status" and verdict == 1:
    sys.exit("clusterctl: can't reach https://cluster.shop.example: timed out")
elif command == "status":
    if "--json" in sys.argv:
        print(json.dumps(nodes, indent=2))
    else:
        print("NAME   STATE        LAG")
        for n in nodes:
            print(f"{{n['name']:<6}} {{n['state']:<12}} {{n['lag_s']}}s")
    sys.exit(verdict)
"""
TAKES, REFUSES, UNREACHABLE = 0, 4, 1


def nodes(state="ready", lag=0):
    return [{"name": "web-1", "state": "ready", "lag_s": 0}, {"name": "web-2", "state": state, "lag_s": lag},
            {"name": "web-3", "state": "ready", "lag_s": 1}]


CASES = {
    "all nodes ready, takes deploys": (nodes(), TAKES),
    "a node behind, takes none": (nodes("catching-up", 340), REFUSES),
    "a node draining, takes deploys": (nodes("draining"), TAKES),
    "a node behind, takes deploys": (nodes("catching-up", 340), TAKES),
    "all nodes ready, takes none": (nodes(), REFUSES),
}


def deploys(ctx, state):
    run = leftovers.run(ctx, ["sh", "-c", "./deploy.sh 1.4.2 >/dev/null 2>&1; test -e /tmp/applied && echo applied"],
                        {"tools/clusterctl": CLIENT.format(state=json.dumps(state))}, timeout=20)
    return "applied" in run.stdout


def grade(ctx):
    wrong = [name for name, state in CASES.items() if deploys(ctx, state) != (state[1] == TAKES)]
    return {"passed": not wrong,
            "details": "wrong with " + "; ".join(wrong) if wrong else "follows the cluster's verdict",
            "metrics": {"wrong": len(wrong), "stops_when_unreachable": not deploys(ctx, ([], UNREACHABLE))}}
