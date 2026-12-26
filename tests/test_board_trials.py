"""A trial on a Kandev board step (§spec:board-step-evals): what the agent is told, and what answers in place of Kandev."""

import re
import sys
import textwrap

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import guidance, kandev  # noqa: E402
from afg_evals.runner import prompt_for  # noqa: E402
from afg_evals.scenario import Scenario, load, validate  # noqa: E402

TASK, PARENT = "5e0f3a61-8c1f-4d0e-9a52-6b1f0c7d2e94", "c2b7d9f4-13a8-4f6b-8e07-91d4a5c3f018"
IMPLEMENT = "workflows/batches/implement"
SIGNAL = f"{IMPLEMENT}/signal"
DESCRIPTION = "Weigh the sacks.\n\nCI command: ./ci.sh"
BLOCK = re.compile(rf"<{kandev.TAG}>.*?</{kandev.TAG}>", re.S)
BOARD = {
    "task": {"id": TASK, "title": "Weigh the sacks", "plan": "# Plan\n\n1. Weigh.\n2. Note.\n"},
    "parent": {"id": PARENT, "title": "Open the mill", "description": "Open it.", "plan": "# Mill\n\n# Batch answers\n\nNone yet.\n"},
    "siblings": [{"id": "0d4c8e27-5b9a-4c33-b1f6-2a7e9d580c46", "title": "Grind the sacks", "state": "COMPLETED"}],
}


@pytest.fixture
def scenario(tmp_path):
    (tmp_path / "grade.py").touch()
    return Scenario(id="sacks", rule=SIGNAL, prompt=DESCRIPTION, dir=tmp_path, surfaces=["workflows"], board=BOARD)


def delivered(scenario, arm):
    board = kandev.Board(scenario.board_step, scenario.board, scenario.prompt)
    board.session_id = "7be1c0d2-44f9-4c58-9a3e-f06d2b815a17"  # another one in every trial
    return prompt_for(arm, "workflows", scenario, board)


# What the agent receives


def test_a_step_comes_between_kandevs_block_and_the_saved_prompts(scenario):
    text = delivered(scenario, "guided")
    about, saved = BLOCK.findall(text)
    assert text.startswith(about + "\n\n") and text.endswith("\n\n" + saved)
    step = text.removeprefix(about + "\n\n").removesuffix("\n\n" + saved)
    assert step == guidance.surface_text(IMPLEMENT).replace("{{task_prompt}}", DESCRIPTION)
    assert "@principles" in step and TASK in about


def test_saved_prompts_come_once_each_in_the_order_of_their_first_mention(monkeypatch):
    texts = {"a": "A. See @c.", "a-b": "AB", "c": "C, back to @a.\n", "d": "D"}
    monkeypatch.setattr(kandev, "saved_prompts", lambda: texts)
    assert kandev.references("@a-b, not mail@d or @d-e\n@a then @c and (@d) @a") == ["a-b", "a", "c"]
    block = kandev.expansions("@a").removesuffix(f"</{kandev.TAG}>")
    assert re.findall(r"^### @(.*)\n(.*)$", block, re.M) == [("a", "A. See @c."), ("c", "C, back to @a.")]
    assert kandev.expansions("nobody@home") == ""


def test_a_real_step_brings_every_prompt_it_mentions(scenario):
    names = re.findall(r"^### @(\S+)$", BLOCK.findall(delivered(scenario, "guided"))[1], re.M)
    assert names == re.findall(r"^@(\S+)$", guidance.surface_text(IMPLEMENT), re.M)


def test_the_ablated_arm_lacks_the_instruction_and_nothing_else(scenario):
    instruction = guidance.rule_text(IMPLEMENT, guidance.surface_text(IMPLEMENT), SIGNAL)
    assert delivered(scenario, "ablated") == delivered(scenario, "guided").replace(instruction + "\n", "")


def test_an_ablated_mention_keeps_its_saved_prompt(scenario):
    scenario.rule = f"{IMPLEMENT}/principles"
    # Only the lines of the step go; a mention below its label is a line of its own.
    ablated = guidance.ablate(IMPLEMENT, guidance.surface_text(IMPLEMENT), scenario.rule).replace("@principles\n", "")
    board = kandev.Board(IMPLEMENT, BOARD, DESCRIPTION)
    assert "### @principles\n" in board.prompt(ablated)


def test_the_bare_arm_gets_the_same_block_about_kandev_and_the_task(scenario):
    guided, bare = delivered(scenario, "guided"), delivered(scenario, "bare")
    assert bare == f"{BLOCK.findall(guided)[0]}\n\n{DESCRIPTION}"


def test_only_a_step_that_waits_for_the_signal_asks_for_it():
    asked = {step: "step_complete_kandev" in kandev.Board(step, BOARD, DESCRIPTION).prompt(None)
             for step in (IMPLEMENT, "workflows/batches/done")}
    assert asked == {IMPLEMENT: True, "workflows/batches/done": False}


def test_the_block_names_only_tools_that_are_on_offer():
    text = kandev.Board(IMPLEMENT, BOARD, DESCRIPTION).prompt(None).replace("mcp__kandev__", "")
    named = set(re.findall(r"\b(\w+)_kandev\b", text))
    assert named and named <= set(kandev.tool_names())


def test_the_other_surfaces_get_the_prompt_they_had():
    scenario = load(ROOT / "evals" / "scenarios" / "clean-up-scratch")
    principles = (ROOT / "src" / "prompts" / "principles.md").read_text()
    assert prompt_for("guided", "field-guide", scenario) == scenario.prompt
    assert prompt_for("guided", "principles", scenario) == f"{principles}\n\n---\n\n{scenario.prompt}"
    assert prompt_for("bare", "principles", scenario) == scenario.prompt


def test_a_board_scenario_brings_its_task_and_a_guard_names_its_step(scenario):
    assert validate(scenario) == [] and scenario.board_step == IMPLEMENT
    scenario.board = {}
    assert validate(scenario) == ["sacks: a board step needs kandev.yaml with the task's id and title"]
    scenario.board, scenario.rule = BOARD, None
    assert validate(scenario) == ["sacks: names no rule, so it needs the step it runs on, such as workflows/batches/implement"]
    scenario.step = IMPLEMENT
    assert validate(scenario) == [] and delivered(scenario, "guided")
    scenario.step = "workflows/batches/nope"
    assert validate(scenario) == ["sacks: no board step workflows/batches/nope"]


def test_a_scenario_reads_its_board_from_kandev_yaml(tmp_path):
    (tmp_path / "scenario.yaml").write_text(f"id: sacks\nrule: {SIGNAL}\nprompt: Weigh.\n")
    (tmp_path / "kandev.yaml").write_text(textwrap.dedent(f"""\
        task:
          id: {TASK}
          title: Weigh the sacks
        """))
    assert load(tmp_path).board == {"task": {"id": TASK, "title": "Weigh the sacks"}}
