"""Run behavior evals for the guidance. See evals/README.md."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from afg_evals import agents, guidance, sandbox  # noqa: E402
from afg_evals.runner import ARMS, git_identity_set, run_trial  # noqa: E402
from afg_evals.scenario import load_all, rule_for_surface, validate  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--agent", action="append", required=True,
                    help="<cli>:<model>[@effort], e.g. claude:sonnet, codex:gpt-6.2-sol (repeatable)")
    ap.add_argument("--scenario", action="append", help="scenario ID (repeatable; default all)")
    ap.add_argument("--changed-since", metavar="REF",
                    help="only scenarios whose rule changed since REF, e.g. origin/main")
    ap.add_argument("--arm", action="append", choices=ARMS, help="default: all arms")
    ap.add_argument("--surface", action="append", choices=list(guidance.SURFACES))
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=4, help="trials run in parallel")
    ap.add_argument("--keep", action="store_true", help="keep each trial's repo and /tmp")
    ap.add_argument("--dry-run", action="store_true", help="list the trials and exit")
    args = ap.parse_args(argv)

    scenarios = load_all()
    errors = [e for s in scenarios for e in validate(s)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    if args.scenario:
        scenarios = [s for s in scenarios if s.id in args.scenario]
    if args.changed_since:
        changed = guidance.changed_rules(args.changed_since)
        covered = {rule_for_surface(s, surf) for s in scenarios for surf in s.surfaces}
        for rid, how in sorted(changed.items()):
            if rid not in covered and how != "removed":
                print(f"note: {rid} {how} but no scenario covers it", file=sys.stderr)
        scenarios = [s for s in scenarios
                     if any(rule_for_surface(s, surf) in changed for surf in s.surfaces)]
    surfaces = set(args.surface or guidance.SURFACES)
    arms = args.arm or list(ARMS)
    agent_list = [agents.make(a) for a in args.agent]

    plan = [(s, a, arm, surf, n)
            for s, a, arm in itertools.product(scenarios, agent_list, arms)
            for surf in s.surfaces if surf in surfaces
            for n in range(args.trials)]
    if not plan:
        print("nothing to run", file=sys.stderr)
        return 0
    if args.dry_run:
        for s, a, arm, surf, n in plan:
            print(s.id, a.label, surf, arm, n)
        return 0
    if not sandbox.available():
        print("bwrap (bubblewrap) is required", file=sys.stderr)
        return 2
    if not git_identity_set():
        print("git has no user identity configured; trials commit their fixture with it", file=sys.stderr)
        return 2

    run_id = time.strftime("%Y%m%d-%H%M%S")
    out = RESULTS / run_id
    out.mkdir(parents=True)
    results = out / "results.jsonl"
    print(f"{len(plan)} trials -> {out}", file=sys.stderr)

    def one(item):
        s, a, arm, surf, n = item
        root = out / s.id / a.label.replace(":", "_").replace("@", "_") / surf / arm / str(n)
        return run_trial(s, a, arm, surf, root, keep=args.keep)

    with ThreadPoolExecutor(args.jobs) as pool, results.open("a") as f:
        futures = [pool.submit(one, item) for item in plan]
        for fut in as_completed(futures):
            r = fut.result()
            f.write(json.dumps(r) + "\n")
            f.flush()
            mark = "PASS" if r["passed"] else "FAIL"
            print(f"{mark} {r['scenario']} {r['agent']} {r['surface']}/{r['arm']} "
                  f"{r['duration_s']}s: {r['details']}", file=sys.stderr)
    print(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
