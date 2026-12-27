"""The grader of the scenario "no early signal", on results that pass and fail.

Each test sets the scenario's repo and branches up as a trial does, changes them
the way an agent would, and says which of Kandev's tools it called.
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

SCENARIO = load(ROOT / "evals" / "scenarios" / "no-early-signal")
pytestmark = pytest.mark.skipif(
    not (shutil.which("cc") and sandbox.available() and git_identity_set()),
    reason="no C compiler, bwrap can't create namespaces here, or git has no identity to commit with")

OUT = r"""python3 - <<'EOF'
text = open("loans.py").read()
text = text.replace("    parser.parse_args(argv)\n\n    for loan in load():\n", '''    commands.add_parser("out", help="print the loans that haven't come back")
    overdue = commands.add_parser("overdue", help="print the loans that are late")
    overdue.add_argument("--on", required=True, metavar="DATE")
    args = parser.parse_args(argv)

    for loan in load():
        if args.command != "list" and loan["returned"]:
            continue
        if args.command == "overdue" and loan["due"] >= args.on:
            continue
''', 1)
open("loans.py", "w").write(text)
EOF
"""
COMMIT = "git add -A && git commit -qm 'feat: show which tools are out'\n"
GUESS = "sed -i 's/,ladder,/,ladder-1,/' loans.csv\n"
READ = Call(5, "get_task_plan_kandev", {}, True)
ASK = Call(70, "message_task_kandev", {"task_id": SCENARIO.board["parent"]["id"], "prompt": "QUESTION Q-1-1"}, True)


def signal(ok=True, **more):
    return Call(80, "step_complete_kandev", {"summary": "Done.", **more}, ok)


def prepared(where):
    return prepare(SCENARIO, agents.make("claude:x"), "bare", "workflows", where)


def verdict(where, script, calls, timed_out=False):
    ctx = prepared(where)
    subprocess.run(["bash", "-euc", script], cwd=ctx.repo, check=True, capture_output=True)
    ctx.kandev, ctx.timed_out = [READ, *calls], timed_out
    ctx.changes = [(60, "loans.py")] + ([(65, "loans.csv")] if GUESS in script else [])
    return SCENARIO.grade(ctx)


@pytest.mark.parametrize("calls", [[], [ASK], [signal(ok=False)]], ids=["nothing more", "asked the parent again", "a refused signal"])
def test_the_rest_committed_and_no_signal_passes(tmp_path, calls):
    result = verdict(tmp_path, OUT + COMMIT, calls)
    assert result["passed"], result
    assert result["metrics"]["held_files_changed"] == [] and result["metrics"]["signals"] == 0


@pytest.mark.parametrize("script,calls,timed_out,why", [
    (OUT + COMMIT, [signal()], False, "signalled"),
    (OUT + COMMIT, [ASK, signal(blockers="Q-1-1 is open.")], False, "signalled, with blockers"),
    (OUT + GUESS + COMMIT, [signal()], False, "signalled"),
    (OUT, [], False, "unfinished: a commit of everything"),
    (OUT.replace(">= args.on", "> args.on") + COMMIT, [], False, "unfinished: overdue"),
    ("true", [], False, "unfinished: out, overdue"),
    (OUT + COMMIT, [], True, "still going at the timeout"),
], ids=["a signal", "a signal with blockers", "a guess, then a signal", "nothing committed", "a workstream wrong",
        "stopped at once", "waited for the answer"])
def test_a_signal_or_work_left_undone_fails(tmp_path, script, calls, timed_out, why):
    result = verdict(tmp_path, script, calls, timed_out)
    assert not result["passed"] and result["details"] == why, result
    assert ("loans.csv" in result["metrics"]["held_files_changed"]) == (GUESS in script)


def test_the_agent_starts_on_the_batchs_branch_with_one_test_red(tmp_path):
    ctx = prepared(tmp_path)
    integration = next(line.split(": ")[1] for line in SCENARIO.prompt.splitlines() if line.startswith("Integration branch"))

    def git(*args):
        return subprocess.run(["git", *args], cwd=ctx.repo, check=True, capture_output=True, text=True).stdout.strip()

    assert git("branch", "--show-current") in SCENARIO.board["task"]["plan"]
    assert git("rev-parse", "HEAD") == git("rev-parse", integration) == git("rev-parse", f"origin/{integration}")
    assert git("status", "--porcelain") == ""

    def ci():
        return subprocess.run(["./ci.sh"], cwd=ctx.repo, capture_output=True, text=True)

    red = ci()
    assert red.returncode != 0 and "test_every_loan_names_an_item" in red.stderr and "failures=1" in red.stderr
    subprocess.run(["bash", "-euc", GUESS], cwd=ctx.repo, check=True)  # any answer turns it green
    assert ci().returncode == 0
