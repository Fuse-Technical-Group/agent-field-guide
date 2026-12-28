"""Run behavior evals for the guidance. See evals/README.md."""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from afg_evals import agents, guidance, kandev, sandbox  # noqa: E402
from afg_evals.runner import ARMS, crashed, git_identity_set, run_trial, unreached, utc_now  # noqa: E402
from afg_evals.scenario import load_all, rule_for_surface, scenarios_by_rule, validate  # noqa: E402

EVALS = Path(__file__).resolve().parent
RESULTS = EVALS / "results"  # logs; gitignored
RECORDS = EVALS / "records"  # one committed file per run


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(EVALS), *args],
                          capture_output=True, text=True).stdout.strip()


def uncommitted() -> bool:
    """Whether something that a run measures, or measures with, isn't in the commit that its record names."""
    paths = [":/src", ":/dist", ":/evals/run.py", ":/evals/afg_evals", ":/evals/scenarios"]
    return bool(git("status", "--porcelain", "--", *paths))


def write_record(path: Path, manifest: dict, trials: list[dict], complete: bool) -> None:
    """The run's committed record: what ran, against what, and each trial's
    outcome. Logs stay in results/. It is published, so it holds no path of your home."""
    keep = [{k: v for k, v in t.items() if k != "dir"} for t in trials]
    keep.sort(key=lambda t: (t["scenario"], t["surface"], t["agent"], t["arm"], t["started_at"]))
    doc = {**manifest, "finished_at": utc_now(), "complete": complete, "trials": keep}
    path.write_text(json.dumps(doc, indent=1).replace(str(sandbox.HOME), "~") + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--agent", action="append", required=True,
                    help="<cli>:<model>[@effort], e.g. claude:sonnet, codex:gpt-6.2-sol (repeatable)")
    ap.add_argument("--scenario", action="append", help="scenario ID (repeatable; default all)")
    ap.add_argument("--changed-since", metavar="REF",
                    help="only scenarios whose rule changed since REF, e.g. origin/main; "
                         "leaves guards out")
    ap.add_argument("--arm", action="append", choices=ARMS, help="default: all arms")
    ap.add_argument("--surface", action="append", choices=list(guidance.SURFACES))
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=4, help="trials run in parallel")
    ap.add_argument("--keep", action="store_true", help="keep each trial's repo, /tmp and home directory")
    ap.add_argument("--dry-run", action="store_true", help="list the trials and exit")
    args = ap.parse_args(argv)

    scenarios = load_all()
    errors = [e for s in scenarios for e in validate(s)]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    if args.scenario:
        scenarios = [s for s in scenarios if s.id in args.scenario]
    surfaces = set(args.surface or guidance.SURFACES)
    if args.changed_since:
        changed = guidance.changed_rules(args.changed_since)
        covered = scenarios_by_rule(scenarios)
        for rid, how in sorted(changed.items()):
            if rid.split("/")[0] not in surfaces:
                continue
            if how == "reordered":
                print(f"note: {rid}: its instructions changed places", file=sys.stderr)
            elif rid.endswith('"'):  # text without an ID, by its opening words
                print(f"note: {rid} {how}" + ("" if how == "removed" else
                      " but it has no label, so no scenario covers it"), file=sys.stderr)
            elif how == "removed":
                print(f"note: {rid} removed. If it has guards, run them with --scenario", file=sys.stderr)
            elif rid not in covered:
                print(f"note: {rid} {how} but no scenario covers it", file=sys.stderr)
        scenarios = [s for s in scenarios
                     if any(rule_for_surface(s, surf) in changed for surf in s.surfaces)]
    arms = args.arm or list(ARMS)
    agent_list = [agents.make(a) for a in args.agent]

    # A guard has no rule to remove, so it runs the full guidance only. It has
    # none that can change either, on a surface where the scenario is a guard.
    plan = [(s, a, arm, surf, n)
            for s, a, arm in itertools.product(scenarios, agent_list, arms)
            for surf in s.surfaces if surf in surfaces
            and (rule_for_surface(s, surf) in changed if args.changed_since
                 else rule_for_surface(s, surf) or arm == "guided")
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
    tools = "TOOLS in evals/afg_evals/sandbox.py"
    if absent := sorted({a.name for a in agent_list if not sandbox.has_command(a.name)}):
        print(f"trials can't run {', '.join(absent)}: install it, or if it is in your home directory, "
              f"add its folder to {tools}", file=sys.stderr)
        return 2
    if missing := sandbox.missing_commands():
        print(f"note: trials don't have these commands from your home directory: {', '.join(missing)}. "
              f"If a scenario needs one, add its folder to {tools}", file=sys.stderr)

    while True:  # another run can have started in this second
        started_at = utc_now()
        run_id = started_at.replace("-", "").replace(":", "")  # 20261221T222411Z
        out = RESULTS / run_id
        try:
            out.mkdir(parents=True)
            break
        except FileExistsError:
            time.sleep(0.2)
    results = out / "results.jsonl"
    RECORDS.mkdir(exist_ok=True)
    record = RECORDS / f"{run_id}.json"
    manifest = {
        "run_id": run_id, "started_at": started_at,
        "guidance": {"commit": git("rev-parse", "HEAD"),
                     "dirty": uncommitted()},
        "agents": [{"spec": a.label, "cli": a.name, "cli_version": a.version(),
                    "model": a.model, "effort": a.effort} for a in agent_list],
        "options": {"scenarios": sorted({s.id for s in scenarios}), "arms": arms,
                    "surfaces": sorted(surfaces), "trials": args.trials,
                    "changed_since": args.changed_since},
    }
    if any(surf == "workflows" for _, _, _, surf, _ in plan):
        manifest["kandev_version"] = kandev.VERSION
    print(f"{len(plan)} trials -> {out}", file=sys.stderr)

    def one(item):
        s, a, arm, surf, n = item
        root = out / s.id / a.label.replace(":", "_").replace("@", "_") / surf / arm / str(n)
        return run_trial(s, a, arm, surf, root, keep=args.keep)

    done: dict = {}  # the finished trials' results, by future
    broke = 0
    complete = False
    try:
        with ThreadPoolExecutor(args.jobs) as pool, results.open("a") as f:
            futures = [pool.submit(one, item) for item in plan]

            def keep(fut):
                r = done[fut] = fut.result()
                f.write(json.dumps(r) + "\n")
                f.flush()
                mark = "CRASH" if crashed(r) else "NO KANDEV" if unreached(r) else "PASS" if r["passed"] else "FAIL"
                print(f"{mark} {r['scenario']} {r['agent']} {r['surface']}/{r['arm']} "
                      f"{r['duration_s']}s: {r['details']}", file=sys.stderr)

            try:
                for fut in as_completed(futures):
                    if isinstance(exc := fut.exception(), Exception):
                        # The harness failed on this trial. The others are worth as much as before.
                        broke += 1
                        s, a, arm, surf, _ = plan[futures.index(fut)]
                        print(f"BROKE {s.id} {a.label} {surf}/{arm}: {exc!r}", file=sys.stderr)
                    else:
                        keep(fut)
            except BaseException:
                # Leaving the block waits for every trial that is still queued.
                pool.shutdown(wait=False, cancel_futures=True)
                # Those that run already are paid for, so wait for them.
                for fut in as_completed([f for f in futures if f not in done and not f.cancelled()]):
                    if not fut.exception():
                        keep(fut)
                raise
        complete = not broke
    finally:
        if done:
            write_record(record, manifest, list(done.values()), complete)
    if not done:
        return 1
    print(record)
    return 1 if broke else 0


if __name__ == "__main__":
    sys.exit(main())
