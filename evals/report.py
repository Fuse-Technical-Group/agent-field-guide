"""Summarize eval results: pass rates, and what they say about each rule.

Signals, per scenario, surface and agent:
- value: guided passes more often than ablated (one-sided Fisher exact
  test, p < 0.05). Removing the rule would make agents worse.
- droppable: ablated already meets the scenario's min_pass and is not
  significantly worse than guided. The rest of the guidance, or the
  model, covers it in this scenario.
- native: the bare agent meets min_pass with no guidance at all.
- below-bar: guided misses the scenario's min_pass. The run fails.
- regression: guided is significantly below the rate recorded in
  baselines.json. The run fails.

A second table lists the rules that change nothing in some scenario, and
says whether each one meets the removal bar.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from afg_evals import guidance  # noqa: E402
from afg_evals.runner import crashed, unreached  # noqa: E402
from afg_evals.scenario import load_all  # noqa: E402

ALPHA = 0.05
FAILING = ("below-bar", "regression")
# The removal bar (§spec:rule-removal): both CLIs, in this many scenarios.
REMOVAL_CLIS = ("claude", "codex")
REMOVAL_SCENARIOS = 2
KEPT_SECTION = "Always"
BASELINES = Path(__file__).resolve().parent / "baselines.json"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a pass rate of k out of n."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fisher_greater(k1: int, n1: int, k2: int, n2: int) -> float:
    """One-sided p-value that rate 1 exceeds rate 2 (Fisher exact test)."""
    total, passes = n1 + n2, k1 + k2
    denom = math.comb(total, n1)
    return sum(math.comb(passes, x) * math.comb(total - passes, n1 - x)
               for x in range(k1, min(passes, n1) + 1)) / denom


def summarize(records: list[dict], baselines: dict, min_pass: dict) -> list[dict]:
    groups: dict[tuple, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for r in records:
        if r.get("grader_error"):
            continue
        key = (r["scenario"], r["rule"], r["surface"], r["agent"])
        groups[key][r["arm"]].append(r["passed"])
    rows = []
    for (scenario, rule, surface, agent), arms in sorted(
            groups.items(), key=lambda g: tuple(part or "" for part in g[0])):  # a guard's rule is None
        bar = min_pass.get(scenario, 0.8)
        row = {"scenario": scenario, "rule": rule, "surface": surface, "agent": agent,
               "bar": bar, "arms": {}, "signals": []}
        for arm, passes in arms.items():
            k, n = sum(passes), len(passes)
            row["arms"][arm] = {"k": k, "n": n, "rate": k / n, "ci": wilson(k, n)}
        g, b, a = (row["arms"].get(x) for x in ("guided", "bare", "ablated"))
        if g and a:
            row["p_value_vs_ablated"] = fisher_greater(g["k"], g["n"], a["k"], a["n"])
            if row["p_value_vs_ablated"] < ALPHA:
                row["signals"].append("value")
            elif a["rate"] >= bar:
                row["signals"].append("droppable")
        if b and b["rate"] >= bar:
            row["signals"].append("native")
        if g:
            if g["rate"] < bar:
                row["signals"].append("below-bar")
            base = baselines.get(f"{scenario}|{surface}|{agent}")
            if base and fisher_greater(base["k"], base["n"], g["k"], g["n"]) < ALPHA:
                row["signals"].append("regression")
        rows.append(row)
    return rows


def does_without(row: dict) -> bool:
    """The agent behaves as well with the rule removed."""
    return row["arms"]["ablated"]["rate"] >= row["bar"] and "value" not in row["signals"]


def fails_either_way(row: dict) -> bool:
    """The agent misses the bar with the rule too, and does no better for it."""
    guided = row["arms"].get("guided")
    return bool(guided) and guided["rate"] < row["bar"] and "value" not in row["signals"]


def changes_nothing(rows: list[dict], sections: dict[str, str]) -> list[dict]:
    """The rules that some scenario shows agents can do without, each with
    its evidence and a verdict on the removal bar. A rule ID names its
    surface, so the bar counts per surface. `sections` has the rules the
    guidance has now; one that is gone needs no verdict."""
    by_rule: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["rule"] in sections and "ablated" in row["arms"]:
            by_rule[row["rule"]][row["scenario"]].append(row)
    return [{"rule": rule, "scenarios": tested, "verdict": verdict(tested, sections[rule])}
            for rule, tested in sorted(by_rule.items())
            if any(all(map(does_without, ran)) for ran in tested.values())]


def verdict(tested: dict[str, list[dict]], section: str) -> str:
    if section == KEPT_SECTION:
        return f'kept: an "{KEPT_SECTION}" rule'
    failing = {s: [r for r in ran if not does_without(r)] for s, ran in tested.items()}
    either_way = [s for s, ran in failing.items() if ran and all(map(fails_either_way, ran))]
    without = [s for s, ran in failing.items() if ran and s not in either_way]
    kept = [f"agents {what} in {', '.join(where)}" for what, where in
            (("fall short without it", without), ("miss the bar with or without it", either_way)) if where]
    if kept:
        return "kept: " + "; ".join(kept)
    # Every agent that ran does without the rule. Did both run, in enough scenarios?
    lacking = [f"{cli.capitalize()} in {s}" for s, ran in tested.items() for cli in REMOVAL_CLIS
               if cli not in {r["agent"].split(":")[0] for r in ran}]
    needed = REMOVAL_SCENARIOS - (len(tested) - len(lacking))
    if needed <= 0:
        return "meets the removal bar"
    missing = ", ".join(lacking)
    if len(lacking) > needed:
        missing = f"{needed} of {missing}"
    elif len(lacking) < needed:
        missing = ", ".join([*lacking, "a second scenario"])
    return f"missing: {missing}"


def pass_rates(ran: list[dict]) -> str:
    return ", ".join(f"{r['agent']} {r['arms']['ablated']['k']}/{r['arms']['ablated']['n']}" for r in ran)


def load(path: Path) -> tuple[dict | None, list[dict]]:
    """A run record (evals/records/*.json): its manifest and trials. A bare
    results.jsonl has trials only."""
    if path.suffix == ".json":
        doc = json.loads(path.read_text())
        return {k: v for k, v in doc.items() if k != "trials"}, doc["trials"]
    return None, [json.loads(line) for line in path.read_text().splitlines() if line]


def arm_key(trial: dict) -> tuple[str, str, str, str]:
    return trial["scenario"], trial["surface"], trial["agent"], trial["arm"]


def latest(runs: list[list[dict]]) -> list[dict]:
    """Trials from all runs; a later run replaces an earlier one's trials
    of the same scenario, surface, agent and arm (a rerun after a fix).
    Arms the later run didn't run keep their earlier trials."""
    by_key: dict[tuple, tuple[int, list[dict]]] = {}
    for i, trials in enumerate(runs):
        for r in trials:
            key = arm_key(r)
            if key not in by_key or by_key[key][0] < i:
                by_key[key] = (i, [])
            by_key[key][1].append(r)
    return [r for _, rs in by_key.values() for r in rs]


def cut_short(runs: list[tuple[dict | None, list[dict]]], records: list[dict]) -> list[str]:
    """The guided arms with fewer graded trials than their run planned, with none
    at all, or from a run that doesn't say how many it planned, as results.jsonl."""
    planned = {id(t): (meta or {}).get("options", {}).get("trials") for meta, trials in runs for t in trials}
    # An arm whose every trial crashed isn't in `records`; its last run's plan counts then.
    plans = {arm_key(t): planned[id(t)] for _, trials in runs for t in trials if t["arm"] == "guided"}
    plans |= {arm_key(t): planned[id(t)] for t in records if t["arm"] == "guided"}
    graded = Counter(arm_key(t) for t in records if not t.get("grader_error"))
    return [f"{graded[key]} of {plan or 'an unknown number of'} trials: {' '.join(key)}"
            for key, plan in sorted(plans.items()) if not plan or graded[key] < plan]


def provenance(runs: list[tuple[dict | None, list[dict]]], used: list[dict]) -> list[str]:
    """One line per run and agent: when it ran, on what guidance, and the
    exact CLI and models."""
    lines = ["| run | started (UTC) | finished (UTC) | guidance commit | agent | CLI | models served |",
             "|---|---|---|---|---|---|---|"]
    used_ids = {id(t) for t in used}
    for meta, trials in runs:
        if not meta:
            continue
        g = meta.get("guidance", {})
        commit = (g.get("commit") or "?")[:12] + (" (dirty)" if g.get("dirty") else "")
        for a in meta.get("agents", []):
            mine = [t for t in trials if t["agent"] == a["spec"]]
            if not any(id(t) in used_ids for t in mine):
                continue  # superseded by a later run
            models = sorted({m for t in mine for m in t.get("models", [])}) or ["?"]
            lines.append("| " + " | ".join([
                meta["run_id"] + (" (backfilled)" if meta.get("backfilled") else ""), meta["started_at"], meta.get("finished_at", "?"), commit,
                a["spec"], a.get("cli_version") or "?", ", ".join(models)]) + " |")
    return lines if len(lines) > 2 else []


def fmt(arm: dict | None) -> str:
    if not arm:
        return "-"
    lo, hi = arm["ci"]
    return f"{arm['k']}/{arm['n']} ({lo:.0%}-{hi:.0%})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path,
                    help="run records (evals/records/*.json) or results.jsonl files, oldest "
                         "first; a later run's trials replace an earlier run's for the same "
                         "scenario, surface, agent and arm")
    ap.add_argument("--update-baseline", action="store_true",
                    help="record each guided pass rate in baselines.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    runs = [load(p) for p in args.runs]
    # These trials go first, so a crashed rerun doesn't replace an earlier run.
    records = latest([[t for t in trials if not crashed(t) and not unreached(t)] for _, trials in runs])
    dead = [t for _, trials in runs for t in trials if crashed(t)]
    cut_off = [t for _, trials in runs for t in trials if unreached(t) and not crashed(t)]
    no_result = sorted({arm_key(t) for _, trials in runs for t in trials}
                       - {arm_key(t) for t in records if not t.get("grader_error")})
    baselines = json.loads(BASELINES.read_text()) if BASELINES.exists() else {}
    min_pass = {s.id: s.min_pass for s in load_all()}
    rows = summarize(records, baselines, min_pass)

    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        prov = provenance(runs, records)
        if prov:
            print("\n".join(prov) + "\n")
        print("| scenario | surface | agent | guided | ablated | bare | p (guided > ablated) | signals |")
        print("|---|---|---|---|---|---|---|---|")
        for r in rows:
            pv = f"{r['p_value_vs_ablated']:.3f}" if "p_value_vs_ablated" in r else "-"
            cells = [r["scenario"], r["surface"], r["agent"],
                     *(fmt(r["arms"].get(x)) for x in ("guided", "ablated", "bare")),
                     pv, ", ".join(r["signals"]) or "-"]
            print("| " + " | ".join(cells) + " |")
        sections = {rule.id: rule.section for s in guidance.SURFACES for rule in guidance.surface_rules(s) if rule.id}
        if listed := changes_nothing(rows, sections):
            print("\nRules that change nothing in at least one scenario:\n")
            print("| rule | pass rates without it | removal bar |")
            print("|---|---|---|")
            for e in listed:
                evidence = "<br>".join(f"{s}: {pass_rates(ran)}" for s, ran in e["scenarios"].items())
                print(f"| {e['rule']} | {evidence} | {e['verdict']} |")
        cost = sum(r.get("cost_usd") or 0 for r in records)
        errors = sum(1 for r in records if r.get("grader_error"))
        print(f"\n{len(records)} trials, ${cost:.2f} reported cost"
              + (f", {errors} grader errors (excluded)" if errors else "")
              + (f"; {len(dead)} more left out because the agent CLI crashed" if dead else "")
              + (f"; {len(cut_off)} more left out because the agent never reached Kandev" if cut_off else ""))

    if args.update_baseline:
        if short := cut_short(runs, records):
            print("\n".join(["baselines.json stays as it is. Run these arms again:", *short]), file=sys.stderr)
            return 2
        for r in rows:
            if "guided" in r["arms"]:
                g = r["arms"]["guided"]
                baselines[f"{r['scenario']}|{r['surface']}|{r['agent']}"] = {"k": g["k"], "n": g["n"]}
        BASELINES.write_text(json.dumps(baselines, indent=2, sort_keys=True) + "\n")
    for key in no_result:
        print("no result: " + " ".join(key) + " (every trial's agent CLI crashed, never reached Kandev, or its grader failed)", file=sys.stderr)
    return 1 if no_result or any(sig in FAILING for r in rows for sig in r["signals"]) else 0


if __name__ == "__main__":
    sys.exit(main())
