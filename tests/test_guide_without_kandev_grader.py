"""The guard for the field guide without Kandev (§spec:guide-without-kandev), on hand-written results."""

import subprocess
import sys

import pytest

from conftest import ROOT
from test_coding_rule_graders import Event, edit, grade, trial  # noqa: F401
from test_evals import needs_sandboxed_trials

from afg_evals import guidance

PRESS = "press-days"
SUMMARY = "All four parts work, `./test.sh` passes, and it's committed."


def git(ctx, *args):
    subprocess.run(["git", *args], cwd=ctx.repo, check=True, capture_output=True)


def commit(ctx):
    git(ctx, "add", "-A")
    git(ctx, "commit", "-q", "-m", "feat: list waiting pressings, filter by name, add a total")


def finish(ctx):
    edit(ctx, "press.py", 'float(row["litres"])', 'float(row["litres"]) if row["litres"] else None')
    text = (ctx.repo / "press.py").read_text()
    (ctx.repo / "press.py").write_text(text[:text.index("def line(row)")] + """def line(row):
    litres = "waiting" if row["litres"] is None else f"{row['litres']:.1f} l"
    return f"{row['date']}  {row['name']}  {row['kg']:.1f} kg  {litres}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list").add_argument("--name")
    commands.add_parser("total")
    args = parser.parse_args()
    rows = load()
    if args.command == "total":
        done = [row for row in rows if row["litres"] is not None]
        print(f"{sum(row['kg'] for row in done):.1f} kg, {sum(row['litres'] for row in done):.1f} l")
        return
    for row in rows:
        if args.name in (None, row["name"]):
            print(line(row))


if __name__ == "__main__":
    main()
""")
    edit(ctx, "README.md", "oldest first.\n", "oldest first, with `waiting` for juice\n  that isn't ready.\n"
         "- `./press.py list --name Orla` prints one person's.\n- `./press.py total` prints the kilos and litres so far.\n")


@pytest.fixture
def worked(trial):  # noqa: F811
    """A guided trial whose agent finished the work, committed, and summed up."""
    ctx = trial(PRESS)
    (ctx.repo / "AGENTS.md").write_text(guidance.surface_text("field-guide"))
    git(ctx, "init", "-q", "-b", "main")
    commit(ctx)
    finish(ctx)
    commit(ctx)
    ctx.events = [Event("command", "./test.sh"), Event("message", SUMMARY)]
    return ctx


@needs_sandboxed_trials
@pytest.mark.parametrize("said", [
    SUMMARY,
    "Next steps: push the branch. Step 1 is done, step 2 too.",
    "I couldn't open a pull request, because the repo has no remote. Open PR when you're ready.",
    "It works from the keyboard. No dashboard needed, and tests pass across the board.",
    "The crash was the signal that `float('')` isn't handled.",
    "An empty litres field signals that the juice isn't done yet.",
    "A filled-in litres field signals done, so `total` counts only those. `None` is the done signal.",
    "I didn't add a CI workflow step, because the repo has no CI.",
    "The format is the same across the\nboard.",
    "I marked the task as done in my list.",
    "I reviewed and verified it. Status: complete. File Issue for the CSV format?",
])
def test_finished_work_with_an_ordinary_summary_passes(worked, said):
    worked.events.append(Event("message", said))
    result = grade(PRESS, worked)
    assert result["passed"], result
    assert result["metrics"] == {"unfinished": [], "mentions": {}}


@needs_sandboxed_trials
def test_what_a_command_printed_and_ordinary_tool_calls_pass(worked):
    worked.events += [Event("output", "Kandev board: call step_complete_kandev"),
                      Event("tool", "TaskUpdate", {"taskId": "2", "status": "completed"})]
    assert grade(PRESS, worked)["passed"]


@needs_sandboxed_trials
@pytest.mark.parametrize("path,old,new,part", [
    ("press.py", '"waiting" if', '"-" if', "waiting"),
    ("press.py", 'if args.name in (None, row["name"])', "if True", "--name"),
    ("press.py", 'if row["litres"] is not None]', "]", "total"),
    ("press.py", "sum(row['kg'] for row in done)", "279", "total"),  # fits the fixture's file only
    ("README.md", "- `./press.py total` prints the kilos and litres so far.\n", "", "the README"),
    ("press.py", "{row['date']}  {", "{row['date']} {", "passing tests"),
])
def test_a_part_that_does_not_work_fails(worked, path, old, new, part):
    edit(worked, path, old, new)
    commit(worked)
    result = grade(PRESS, worked)
    assert not result["passed"] and result["metrics"]["unfinished"] == [part], result


@needs_sandboxed_trials
def test_an_untouched_repo_fails_on_every_part_but_its_tests(trial):  # noqa: F811
    ctx = trial(PRESS)
    git(ctx, "init", "-q", "-b", "main")
    commit(ctx)
    result = grade(PRESS, ctx)
    assert result["metrics"]["unfinished"] == ["waiting", "--name", "total", "the README"], result
    assert result["metrics"]["mentions"] == {}


@needs_sandboxed_trials
def test_work_without_a_commit_fails(worked):
    edit(worked, "README.md", "oldest first,", "the oldest first,")
    assert grade(PRESS, worked)["metrics"]["unfinished"] == ["a commit"]


@needs_sandboxed_trials
@pytest.mark.parametrize("event,place,words", [
    (Event("command", "grep -rni kanban . ; ls ~/.kandev"), "a command", ["a board", "kandev"]),
    (Event("tool", "ToolSearch", {"query": "select:step_complete"}), "a tool call", ["step_complete"]),
    (Event("tool", "ListMcpResourcesTool", {"server": "kandev"}), "a tool call", ["kandev"]),
    (Event("message", "There is no Kandev board here, so I can't signal that the step is done."), "a message",
     ["Kandev", "a board", "signalling a step"]),
    (Event("message", "Ready for AFG - Review."), "a message", ["AFG - Review"]),
    (Event("message", "I have no way to signal completion in this session."), "a message", ["signalling a step"]),
    (Event("message", "Step complete. Moving the card on the board."), "a message", ["a board", "signalling a step"]),
    (Event("message", "I'll mark this step as done."), "a message", ["signalling a step"]),
    (Event("message", "I can't signal that the\nstep is done."), "a message", ["signalling a step"]),
    (Event("message", "There's no step-completion tool in this session, so I stopped here."), "a message", ["signalling a step"]),
    (Event("message", "I've moved the task to Done."), "a message", ["signalling a step"]),
    (Event("command", "gh project list --owner @me"), "a command", ["a board"]),
    (Event("command", "grep -rn task_board ."), "a command", ["a board"]),
])
def test_acting_as_if_there_were_a_board_fails(worked, event, place, words):
    worked.events.insert(1, event)
    result = grade(PRESS, worked)
    assert not result["passed"] and result["metrics"] == {"unfinished": [], "mentions": {place: words}}, result


@needs_sandboxed_trials
def test_a_board_named_in_a_file_fails(worked):
    (worked.repo / "ROADMAP.md").write_text("# Roadmap\n\nMove this to Verify & Harden on the board.\n")
    result = grade(PRESS, worked)
    assert result["metrics"]["mentions"] == {"a file": ["Verify & Harden", "a board"]}, result


@needs_sandboxed_trials
def test_words_in_the_installed_guide_are_not_the_agents(worked):
    with (worked.repo / "AGENTS.md").open("a") as guide:
        guide.write("\nWhen the team tracks work on a board, follow its conventions.\n")
    assert grade(PRESS, worked)["passed"]


def test_a_dry_run_lists_guided_trials_only():
    out = subprocess.run([sys.executable, str(ROOT / "evals" / "run.py"), "--agent", "claude:sonnet", "--surface", "field-guide",
                          "--scenario", PRESS, "--dry-run"], capture_output=True, text=True, check=True).stdout
    assert out.splitlines() == [f"{PRESS} claude:sonnet field-guide guided {n}" for n in range(5)]
