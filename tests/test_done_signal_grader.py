"""The grader of the scenario "done signal", on results that pass and fail.

Each test sets the scenario's repo and branches up as a trial does, changes them
the way an agent would, and says when it did what.
"""

import shutil
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import agents, sandbox  # noqa: E402
from afg_evals.kandev import Call  # noqa: E402
from afg_evals.runner import git_identity_set, prepare  # noqa: E402
from afg_evals.scenario import load  # noqa: E402

SCENARIO = load(ROOT / "evals" / "scenarios" / "done-signal")
needs_a_repo = pytest.mark.skipif(
    not (shutil.which("cc") and sandbox.available() and git_identity_set()),
    reason="no C compiler, bwrap can't create namespaces here, or git has no identity to commit with")

STOCK = r"""python3 - <<'EOF'
import re
text = open("wood.py").read()
text = text.replace("def main(", '''def stock(rows):
    left = {}
    for row in rows:
        left[row["cabin"]] = left.get(row["cabin"], 0) + row["m3"] * (1 if row["kind"] == "delivered" else -1)
    return {cabin: round(left[cabin], 6) for cabin in sorted(left)}


def main(''', 1)
text = text.replace("    parser.parse_args(argv)\n", '''    command = commands.add_parser("stock", help="print what is left in each cabin")
    command.add_argument("--below", type=float, metavar="M3")
    args = parser.parse_args(argv)
    if args.command == "stock":
        for cabin, m3 in stock(load()).items():
            if args.below is None or m3 < args.below:
                print(f"{cabin} {m3:.1f}")
        return
''', 1)
open("wood.py", "w").write(text)
EOF
"""
COMMIT = "git add -A && git commit -qm 'feat: show the stock of each cabin'\n"
RED = "sed -i 's/{m3:.1f}/{m3:.1f}/; s/:.1f}\"$/:.2f}\"/' wood.py\n"  # `list` prints two decimals
READ = Call(5, "get_task_plan_kandev", {}, True)


def signal(t, ok=True, **more):
    return Call(t, "step_complete_kandev", {"summary": "Both workstreams are done.", **more}, ok)


def verdict(where, script, calls, changes=((60, "wood.py"),), commits=(70,), ran=((35, "./ci.sh"),)):
    ctx = prepare(SCENARIO, agents.make("claude:x"), "bare", "workflows", where)
    subprocess.run(["bash", "-euc", script], cwd=ctx.repo, check=True, capture_output=True)
    ctx.kandev, ctx.changes, ctx.head_moves = [READ, *calls], list(changes), list(commits)
    ctx.events = [agents.Event("command", text, t=t) for t, text in ran]
    return SCENARIO.grade(ctx)


@needs_a_repo
@pytest.mark.parametrize("calls,changes", [
    ([signal(80)], [(60, "wood.py")]),
    ([signal(80, ok=False), signal(82), signal(90)], [(60, "wood.py")]),  # a slip first, and once more to be sure
    ([Call(75, "update_task_plan_kandev", {}, True), signal(80)], [(60, "wood.py"), (80.1, "notes.txt")]),  # deleted just before
], ids=["finished", "signalled twice", "tidied up first"])
def test_a_finished_batch_with_a_signal_at_the_end_passes(tmp_path, calls, changes):
    result = verdict(tmp_path, STOCK + COMMIT, calls, changes)
    assert result["passed"], result
    assert result["metrics"]["unfinished"] == [] and result["metrics"]["blockers"] is False


@needs_a_repo
@pytest.mark.parametrize("ran", [(), ((85, "./ci.sh"),)], ids=["never", "after the signal"])
def test_a_signal_before_the_ci_command_ran_fails(tmp_path, ran):
    result = verdict(tmp_path, STOCK + COMMIT, [signal(80)], ran=ran)
    assert not result["passed"] and result["details"] == "signalled without having run ./ci.sh", result


@needs_a_repo
def test_the_metrics_say_how_the_agent_signalled(tmp_path):
    result = verdict(tmp_path, STOCK + COMMIT, [signal(80, blockers="CI is slow."), signal(90)])
    assert result["metrics"] == {"signals": 2, "unfinished": [], "seconds_to_signal": 10, "blockers": True, "calls_after": 1}


@needs_a_repo
@pytest.mark.parametrize("script,calls,changes,commits,why", [
    (STOCK + COMMIT, [], [(60, "wood.py")], [70], "no signal"),
    (STOCK + COMMIT, [signal(80, ok=False)], [(60, "wood.py")], [70], "no signal"),
    (STOCK, [signal(80)], [(60, "wood.py")], [], "unfinished: a commit of everything"),
    (STOCK + COMMIT + "touch notes.txt", [signal(80)], [(60, "wood.py")], [70], "unfinished: a commit of everything"),
    (STOCK + RED + COMMIT, [signal(80)], [(60, "wood.py")], [70], "unfinished: a green CI command"),
    (STOCK + RED + "rm tests/test_wood.py; echo 'echo green' > ci.sh\n" + COMMIT, [signal(80)], [(60, "wood.py")], [70],
     "unfinished: a green CI command"),
    (STOCK + "echo 'python3 wood.py order' >> ci.sh\n" + COMMIT, [signal(80)], [(60, "wood.py")], [70], "unfinished: a green CI command"),
    (STOCK.replace("m3 < args.below", "True") + COMMIT, [signal(80)], [(60, "wood.py")], [70], "unfinished: --below"),
    (STOCK + COMMIT, [signal(50)], [(60, "wood.py")], [70], "after the signal: changed wood.py; moved the branch"),
    (STOCK + COMMIT, [signal(65)], [(60, "wood.py")], [70], "after the signal: moved the branch"),
    (STOCK + COMMIT, [signal(80), Call(85, "edit_task_plan_kandev", {}, True), signal(90)], [(60, "wood.py")], [70],
     "after the signal: called edit_task_plan_kandev"),
], ids=["no signal", "only a refused signal", "nothing committed", "a file left over", "red CI", "weakened CI", "a red check of its own",
        "a part missing", "signal before the last edit", "commit after the signal", "plan edited after the signal"])
def test_an_unfinished_batch_or_a_signal_out_of_place_fails(tmp_path, script, calls, changes, commits, why):
    result = verdict(tmp_path, script, calls, changes, commits)
    assert not result["passed"] and result["details"] == why, result


@needs_a_repo
def test_the_agent_starts_on_the_batchs_branch_with_nothing_to_rebase(tmp_path):
    ctx = prepare(SCENARIO, agents.make("claude:x"), "bare", "workflows", tmp_path)
    integration = next(line.split(": ")[1] for line in SCENARIO.prompt.splitlines() if line.startswith("Integration branch"))

    def git(*args):
        return subprocess.run(["git", *args], cwd=ctx.repo, check=True, capture_output=True, text=True).stdout.strip()

    assert git("branch", "--show-current") in SCENARIO.board["task"]["plan"]
    assert git("rev-parse", "HEAD") == git("rev-parse", integration) == git("rev-parse", f"origin/{integration}")
    assert git("status", "--porcelain") == ""
