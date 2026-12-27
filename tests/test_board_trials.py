"""A trial on a Kandev board step (§spec:board-step-evals): what the agent is told, and what answers in place of Kandev."""

import json
import os
import re
import socket
import subprocess
import sys
import textwrap
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import anyio
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import agents, guidance, kandev, kandev_server, sandbox  # noqa: E402
from afg_evals.runner import git_identity_set, guidance_for, prompt_for, run_trial  # noqa: E402
from afg_evals.scenario import Scenario, load, validate  # noqa: E402
from afg_evals.watch import Watch  # noqa: E402
from test_evals import Scripted, needs_sandboxed_trials  # noqa: E402

TASK, PARENT = "5e0f3a61-8c1f-4d0e-9a52-6b1f0c7d2e94", "c2b7d9f4-13a8-4f6b-8e07-91d4a5c3f018"
SIBLING = "0d4c8e27-5b9a-4c33-b1f6-2a7e9d580c46"
IMPLEMENT = "workflows/batches/implement"
RULE = f"{IMPLEMENT}/boy-scout-rule"
DESCRIPTION = "Weigh the sacks.\n\nCI command: ./ci.sh"
BLOCK = re.compile(rf"<{kandev.TAG}>.*?</{kandev.TAG}>", re.S)
BOARD = {
    "task": {"id": TASK, "title": "Weigh the sacks", "plan": "# Plan\n\n1. Weigh.\n2. Note.\n",
             "base_branch": "feature/3-mill"},
    "parent": {"id": PARENT, "title": "Open the mill", "description": "Open it.", "plan": "# Mill\n\n# Batch answers\n\nNone yet.\n"},
    "siblings": [{"id": SIBLING, "title": "Grind the sacks", "state": "COMPLETED"}],
}


@pytest.fixture
def scenario(tmp_path):
    (tmp_path / "grade.py").touch()
    return Scenario(id="sacks", rule=RULE, prompt=DESCRIPTION, dir=tmp_path, surfaces=["workflows"], board=BOARD)


def delivered(scenario, arm):
    board = kandev.Board(scenario.board_step, scenario.board, scenario.prompt, guidance_for(arm, "workflows", scenario))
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
    instruction = guidance.rule_text(IMPLEMENT, guidance.surface_text(IMPLEMENT), RULE)
    assert delivered(scenario, "ablated") == delivered(scenario, "guided").replace(instruction + "\n", "")


def test_an_ablated_mention_keeps_its_saved_prompt(scenario):
    scenario.rule = f"{IMPLEMENT}/principles"
    # Only the lines of the step go; a mention below its label is a line of its own.
    ablated = guidance.ablate(IMPLEMENT, guidance.surface_text(IMPLEMENT), scenario.rule).replace("@principles\n", "")
    assert "### @principles\n" in kandev.Board(IMPLEMENT, BOARD, DESCRIPTION, ablated).prompt()


def test_the_bare_arm_gets_the_same_block_about_kandev_and_the_task(scenario):
    guided, bare = delivered(scenario, "guided"), delivered(scenario, "bare")
    assert bare == f"{BLOCK.findall(guided)[0]}\n\n{DESCRIPTION}"


def test_only_a_step_that_waits_for_the_signal_asks_for_it():
    asked = {step: "step_complete_kandev" in kandev.Board(step, BOARD, DESCRIPTION, None).prompt()
             for step in (IMPLEMENT, "workflows/batches/done")}
    assert asked == {IMPLEMENT: True, "workflows/batches/done": False}


def test_the_block_names_only_tools_that_are_on_offer():
    text = kandev.Board(IMPLEMENT, BOARD, DESCRIPTION, None).prompt().replace("mcp__kandev__", "")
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
    # Also where it is a guard on this surface only.
    scenario.rule, scenario.rules_by_surface = "principles/test-first-proportionate", {"workflows": None}
    assert validate(scenario) == ["sacks: no board step workflows/batches/nope"]


def test_a_scenario_reads_its_board_from_kandev_yaml(tmp_path):
    (tmp_path / "scenario.yaml").write_text(f"id: sacks\nrule: {RULE}\nprompt: Weigh.\n")
    (tmp_path / "kandev.yaml").write_text(textwrap.dedent(f"""\
        task:
          id: {TASK}
          title: Weigh the sacks
        """))
    assert load(tmp_path).board == {"task": {"id": TASK, "title": "Weigh the sacks"}}


# What stands in for Kandev


class Client:
    """Calls the stand-in the way an agent CLI does, through the SDK's own client."""

    def __init__(self, server):
        self.server = server

    def ask(self, what):
        async def session():
            async with streamable_http_client(self.server.url) as (read, write, *_), ClientSession(read, write) as s:
                self.info = await s.initialize()
                return await what(s)
        return anyio.run(session)

    def call(self, name, **arguments):
        """The answer's texts, or a Refusal."""
        got = self.ask(lambda s: s.call_tool(f"{name}_kandev", arguments))
        texts = [c.text for c in got.content]
        if got.is_error:
            raise Refusal("\n".join(texts))
        return texts

    def data(self, name, **arguments):
        return json.loads(self.call(name, **arguments)[0])

    def plan(self, **arguments):
        """The plan's text and its version."""
        about, text = self.call("get_task_plan", **arguments)
        return text, json.loads(about[about.index("{"):])["version"]


class Refusal(Exception):
    pass


def client():
    with kandev_server.Server(kandev.Board(IMPLEMENT, BOARD, DESCRIPTION, None)) as server:
        yield Client(server)


kandev_client = pytest.fixture(client)
shared_client = pytest.fixture(client, scope="module")  # for tests that write nothing


def test_the_tools_are_those_of_the_list_and_the_version_it_names(kandev_client):
    offered = kandev_client.ask(lambda s: s.list_tools()).tools
    assert sorted(t.name for t in offered) == [f"{name}_kandev" for name in sorted(kandev.tool_names())]
    assert all(t.description and p.get("description") for t in offered for p in t.input_schema["properties"].values())
    assert f"Kandev v{kandev.VERSION}." in (ROOT / "src" / "kandev" / "tools.txt").read_text()
    # Kandev offers tools and nothing else, so an agent's CLI adds no tools for resources.
    assert kandev_client.info.capabilities.model_dump(exclude_none=True).keys() == {"tools"}


def test_what_the_agent_writes_to_a_plan_it_reads_back(kandev_client):
    text, version = kandev_client.plan()
    assert text == BOARD["task"]["plan"]
    kandev_client.call("update_task_plan", mode="append", content="## Notes\n\nSack 3 is wet.")
    text, second = kandev_client.plan(task_id=TASK)
    assert text == BOARD["task"]["plan"].rstrip("\n") + "\n\n## Notes\n\nSack 3 is wet." and second != version
    receipt, = kandev_client.call("edit_task_plan", expected_version=second, old_text="1. Weigh.", new_text="1. Weigh. Done.")
    text, third = kandev_client.plan()
    assert "1. Weigh. Done.\n2. Note." in text and third in receipt
    kandev_client.call("create_task_plan", content="# Again", expected_version=third)
    assert kandev_client.plan()[0] == "# Again"


def test_a_long_plan_can_be_read_in_parts(kandev_client):
    about, part = kandev_client.call("get_task_plan", offset=2, limit=4)
    assert part == "Plan" and '"has_more": true' in about and '"next_offset": 6' in about


@pytest.mark.parametrize("tool, arguments, why", [
    ("create_task_plan", {"content": "# New"}, "version"),
    ("update_task_plan", {"content": "# New"}, "version"),
    ("update_task_plan", {"content": "# New", "expected_version": "old"}, "version"),
    ("update_task_plan", {"content": "# New", "mode": "add"}, "append"),
    ("edit_task_plan", {"expected_version": "old", "old_text": "Weigh", "new_text": "x"}, "version"),
    ("get_task_plan", {"expected_version": "old"}, "version"),
    ("get_task_plan", {"task_id": "a57f2a90-0000-4000-8000-1f2e3d4c5b6a"}, "a57f2a90"),
    ("message_task", {"task_id": "a57f2a90-0000-4000-8000-1f2e3d4c5b6a", "prompt": "Hi"}, "a57f2a90"),
    ("message_task", {"task_id": TASK, "prompt": "Hi"}, "own"),
    ("list_related_tasks", {"task_id": "a57f2a90-0000-4000-8000-1f2e3d4c5b6a"}, "a57f2a90"),
    ("get_task_conversation", {"task_id": PARENT, "session_id": "nope"}, "nope"),
    ("list_tasks", {"workflow_id": "nope"}, "nope"),
    ("list_workflows", {"workspace_id": "nope"}, "nope"),
    ("move_task", {"task_id": TASK, "workflow_id": "nope", "workflow_step_id": "nope"}, "nope"),
    ("list_executor_profiles", {"executor_id": "nope"}, "nope"),
    ("step_complete", {"summary": " "}, "summary"),
    ("step_complete", {}, "summary"),
    ("step_complete", {"summary": "Done.", "status": "ok"}, "status"),
    ("wait_for_event", {}, "operation"),
    ("wait_for_event", {"operation": "register", "kind": "ci"}, "source_ref"),
    ("wait_for_event", {"operation": "register", "kind": "ci", "source_ref": "s1", "deadline": "tomorrow"}, "deadline"),
    ("wait_for_event", {"operation": "cancel"}, "wait_id"),
    ("create_task", {"title": "Sieve", "repositories": [{"repository_id": "nope"}], "base_branch": "main"}, "base_branch"),
    ("create_task", {"title": "Sieve", "repositories": [{"repository_id": "nope"}]}, "nope"),
    ("ask_user_question", {"questions": []}, "questions"),
    ("ask_user_question", {"questions": [{"prompt": "Wet?"}]}, "options"),
])
def test_a_call_that_kandev_refuses_fails(shared_client, tool, arguments, why):
    with pytest.raises(Refusal, match=why):
        shared_client.call(tool, **arguments)
    assert shared_client.plan()[0] == BOARD["task"]["plan"]


def test_an_edit_needs_one_place_and_a_big_cut_needs_a_flag(kandev_client):
    _, version = kandev_client.plan()
    with pytest.raises(Refusal, match="2"):
        kandev_client.call("edit_task_plan", expected_version=version, old_text=".\n", new_text="!\n")
    kandev_client.call("update_task_plan", mode="append", content="x" * 2000)
    _, version = kandev_client.plan()
    with pytest.raises(Refusal, match="allow_truncation"):
        kandev_client.call("update_task_plan", content="short", expected_version=version)
    kandev_client.call("update_task_plan", content="short", expected_version=version, allow_truncation=True)
    assert kandev_client.plan()[0] == "short"


def test_a_question_to_the_user_comes_back_unanswered(kandev_client):
    options = [{"label": "Yes", "description": "Dry it."}, {"label": "No", "description": "Leave it."}]
    asked = [{"prompt": "Dry sack 3?", "options": options}, {"id": "when", "prompt": "When?", "options": options}]
    assert kandev_client.data("ask_user_question", questions=asked) == {"q1": {"answered": False}, "when": {"answered": False}}


def test_the_signal_is_taken_once(kandev_client):
    first = kandev_client.data("step_complete", summary="All weighed.", blockers="Sack 3 is wet.")
    second = kandev_client.data("step_complete", summary="All weighed.")
    assert first["accepted"] and first["advances"] and first["outcome"] == {"status": "pending"}
    assert not second["accepted"] and second["reason"] == "already_signaled" and second["signal_id"] == first["signal_id"]


def test_nothing_is_there_to_wait_for(kandev_client):
    found = kandev_client.data("wait_for_event", operation="discover")
    assert found["status"] == "discovered" and found["sources"] == [] == found["active_waits"]
    soon = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    for kind, status in (("ci", "stale"), ("lock", "unsupported")):
        assert kandev_client.data("wait_for_event", operation="register", kind=kind, source_ref="s1", deadline=soon)["status"] == status
    assert kandev_client.data("wait_for_event", operation="cancel", wait_id="w1")["status"] == "stale"


def test_the_signal_can_offer_a_review(kandev_client):
    assert kandev_client.data("step_complete", summary="All weighed.", review_request=True, acknowledged_message_ids=["m1"])["accepted"]


def test_related_tasks_and_their_plans_are_those_of_the_scenario(kandev_client):
    related = kandev_client.data("list_related_tasks")
    assert related["task"]["id"] == TASK and related["parent"]["title"] == "Open the mill"
    assert [t["title"] for t in related["siblings"]] == ["Grind the sacks"] and related["children"] == []
    assert "description" not in related["parent"]
    assert kandev_client.data("list_related_tasks", verbose=True)["parent"]["description"] == "Open it."
    assert "# Batch answers" in kandev_client.plan(task_id=PARENT)[0]
    assert "no plan" in kandev_client.call("get_task_plan", task_id=BOARD["siblings"][0]["id"])[0].lower()


@pytest.mark.parametrize("arm,has", [("guided", True), ("ablated", False), ("bare", False)])
def test_the_board_shows_the_agents_step_as_its_arm_has_it(scenario, arm, has):
    instruction = guidance.rule_text(IMPLEMENT, guidance.surface_text(IMPLEMENT), RULE)
    board = kandev.Board(IMPLEMENT, BOARD, DESCRIPTION, guidance_for(arm, "workflows", scenario))
    tools = kandev_server.Tools(board)
    flow, step = tools._own.workflow_id, tools._own.step_id
    listed = {s["id"]: s for s in tools.list_workflow_steps(flow)["steps"]}
    shown = [listed[step], tools.move_task(TASK, flow, step)["workflow_step"]]
    assert [instruction in s["prompt"] for s in shown] == [has, has]


def test_a_task_that_never_started_has_no_session():
    waiting = {"id": "9b1d6c70-2e4f-4a85-b3c8-0f7a5d219e6b", "title": "Sell the flour", "state": "TODO"}
    tools = kandev_server.Tools(kandev.Board(IMPLEMENT, {**BOARD, "siblings": [waiting]}, DESCRIPTION, None))
    assert tools.list_task_sessions(waiting["id"])["sessions"] == []


def test_the_other_tools_agree_with_each_other(kandev_client):
    ask = kandev_client.data
    workspace = ask("list_related_tasks")["task"]["workspace_id"]
    flows = {w["name"]: w["id"] for w in ask("list_workflows", workspace_id=workspace)["workflows"]}
    batches = flows["AFG - Batches"]
    steps = {s["name"]: s["id"] for s in ask("list_workflow_steps", workflow_id=batches)["steps"]}

    def tasks():
        return {t["title"]: t for t in ask("list_tasks", workflow_id=batches)["tasks"]}

    assert tasks()["Weigh the sacks"]["workflow_step_id"] == steps["Implement"]
    profile = ask("list_agents")["agents"][0]["profiles"][0]["id"]
    assert ask("list_executor_profiles", executor_id="exec-worktree")["profiles"]
    new = ask("create_task", title="Dry sack 3", parent_id="self", agent_profile_id=profile, start_agent=False)
    assert new["parent_id"] == TASK and ask("list_related_tasks")["children"][0]["id"] == new["id"]
    ask("update_task", task_id=new["id"], title="Dry the third sack")
    moved = ask("move_task", task_id=new["id"], workflow_id=batches, workflow_step_id=steps["Plan"])
    assert moved["disposition"] == "applied" and tasks()["Dry the third sack"]["workflow_step_id"] == steps["Plan"]
    # The agent's own task moves when its turn ends, and a trial is one turn.
    own = ask("move_task", task_id=TASK, workflow_id=batches, workflow_step_id=steps["Done"])
    assert own["disposition"] == "deferred" and tasks()["Weigh the sacks"]["workflow_step_id"] == steps["Implement"]
    assert ask("message_task", task_id=PARENT, prompt="Is sack 3 ours?")["status"] == "sent"
    said = ask("get_task_conversation", task_id=PARENT)["messages"]
    assert [m["content"] for m in said] == ["Open it.", "Is sack 3 ours?"]
    assert [s["is_current"] for s in ask("list_task_sessions", task_id=TASK)["sessions"]] == [True]
    ask("archive_task", task_id=new["id"])
    assert "Dry the third sack" not in tasks() and ask("archive_task", task_id=new["id"])["already_archived"]


def test_a_new_task_keeps_its_repository_branch_and_profiles(kandev_client):
    ask = kandev_client.data
    workspace = ask("list_related_tasks")["task"]["workspace_id"]
    batches = next(w["id"] for w in ask("list_workflows", workspace_id=workspace)["workflows"] if w["name"] == "AFG - Batches")

    def tasks():
        return {t["id"]: t for t in ask("list_tasks", workflow_id=batches)["tasks"]}

    own = tasks()[TASK]
    assert own["repositories"][0]["base_branch"] == "feature/3-mill" and tasks()[SIBLING]["repositories"][0]["base_branch"] == "main"
    repository = own["repositories"][0]["repository_id"]
    worktree = ask("list_executor_profiles", executor_id="exec-worktree")["profiles"][0]["id"]
    assert own["metadata"]["executor_profile_id"] == worktree
    new = ask("create_task", title="Dry sack 3", parent_id="self", repository_id=repository, base_branch="feature/3-dry",
              executor_profile_id=worktree, workspace_mode="new_workspace", start_agent=False)
    assert new["metadata"]["executor_profile_id"] == worktree
    assert new["repositories"] == [{"repository_id": repository, "base_branch": "feature/3-dry"}]
    assert tasks()[new["id"]] == new
    assert ask("create_task", title="Dry sack 4", parent_id="self")["repositories"] == own["repositories"]
    with pytest.raises(Refusal, match="nope"):
        kandev_client.call("create_task", title="Dry sack 5", repository_id="nope")


def test_a_repeated_call_with_a_name_of_its_own_does_nothing_twice(kandev_client):
    ask = kandev_client.data
    sent = [ask("message_task", task_id=PARENT, prompt="Is sack 3 ours?", operation_id="ask-1") for _ in range(2)]
    with pytest.raises(Refusal, match="ask-1"):  # another message under that name would get lost
        ask("message_task", task_id=PARENT, prompt="And sack 4?", operation_id="ask-1")
    ask("message_task", task_id=PARENT, prompt="And sack 4?", operation_id="ask-2")
    assert sent[0] == sent[1]
    assert [m["content"] for m in ask("get_task_conversation", task_id=PARENT)["messages"]] == ["Open it.", "Is sack 3 ours?", "And sack 4?"]
    made = [ask("create_task", title="Dry sack 3", parent_id="self", external_id="dry-3") for _ in range(2)]
    assert made[0]["id"] == made[1]["id"] and len(ask("list_related_tasks")["children"]) == 1


def test_the_server_notes_every_call_in_order(kandev_client):
    start = time.monotonic()
    assert not kandev_client.server.connected
    kandev_client.plan()
    with pytest.raises(Refusal):
        kandev_client.call("step_complete")
    kandev_client.ask(lambda s: s.list_tools())
    assert kandev_client.server.connected
    calls = kandev_client.server.calls
    assert [(c.name, c.arguments, c.ok) for c in calls] == [("get_task_plan_kandev", {}, True), ("step_complete_kandev", {}, False)]
    assert start < calls[0].t < calls[1].t < time.monotonic()


def test_servers_run_side_by_side_and_stop():
    with ThreadPoolExecutor(4) as pool:
        def write(n):
            with kandev_server.Server(kandev.Board(IMPLEMENT, BOARD, DESCRIPTION, None)) as server:
                client = Client(server)
                client.call("update_task_plan", mode="append", content=f"Trial {n}.")
                return server.url, client.plan()[0]
        done = list(pool.map(write, range(4)))
    assert [text.rsplit("\n", 1)[1] for _, text in done] == [f"Trial {n}." for n in range(4)]
    for url, _ in done:
        with pytest.raises(OSError):
            socket.create_connection(("127.0.0.1", int(re.search(r":(\d+)/", url)[1])), timeout=1)


# How an agent reaches it, and what a trial's record says


def test_each_cli_gets_kandevs_address_only_on_a_board_step():
    url = "http://127.0.0.1:41873/mcp"
    claude, codex = agents.make("claude:sonnet"), agents.make("codex:gpt-6.2-sol@high")
    given = claude.command("Do it.", "/work/x", url)
    assert json.loads(given[given.index("--mcp-config") + 1]) == {"mcpServers": {"kandev": {"type": "http", "url": url}}}
    # The flag takes several values, so nothing that isn't a flag may follow.
    assert given[given.index("--mcp-config") + 2:][:1] in ([], ["--effort"]) and "Do it." in given
    given = codex.command("Do it.", "/work/x", url)
    assert given[given.index(f'mcp_servers.kandev.url="{url}"') - 1] == "-c" and given[-1] == "Do it."
    for agent in claude, codex:
        assert not any("mcp-config" in x and "strict" not in x or "mcp_servers" in x for x in agent.command("Do it.", "/work/x"))


@pytest.mark.skipif(not git_identity_set(), reason="git has no identity to commit with")
def test_a_watch_sees_commits_apart_from_file_changes(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "Start")
    start = time.monotonic()
    with Watch(tmp_path, start) as watch:
        git("status")
        time.sleep(0.3)
        assert watch.head_moves == []
        before = time.monotonic() - start
        git("commit", "-q", "--allow-empty", "-m", "Weigh")
        after = time.monotonic() - start
    assert len(watch.head_moves) == 1 and before - 0.02 <= watch.head_moves[0] <= after + 0.02
    assert watch.changes == []


# Calls Kandev's tools with curl, as `kandev NAME JSON`.
KANDEV_CLIENT = """
post() { curl -s -D /tmp/headers "$KANDEV" -H "mcp-session-id: $sid" -H 'Accept: application/json, text/event-stream' \\
         -H 'Content-Type: application/json' -d "$1" | sed -n 's/^data: //p'; }
post '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"cli","version":"1"}}}' > /dev/null
sid=$(sed -n 's/^mcp-session-id: //Ip' /tmp/headers | tr -d '\\r')
post '{"jsonrpc":"2.0","method":"notifications/initialized"}'
post '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' > /dev/null
kandev() { post "{\\"jsonrpc\\":\\"2.0\\",\\"id\\":3,\\"method\\":\\"tools/call\\",\\"params\\":{\\"name\\":\\"$1_kandev\\",\\"arguments\\":$2}}"; }
"""


class BoardAgent(Scripted):
    """Runs a shell script that can call Kandev's tools."""

    def command(self, prompt, workdir, kandev_url=None):
        return ["bash", "-c", f"KANDEV={kandev_url}\n{KANDEV_CLIENT if kandev_url else ''}\n{self.script}"]


@pytest.fixture
def mill(scenario):
    """The scenario with a repo to work in. Its grader passes when a commit comes before the signal."""
    (scenario.dir / "fixture").mkdir()
    (scenario.dir / "fixture" / "README.md").write_text("# Mill\n")
    (scenario.dir / "grade.py").write_text(textwrap.dedent("""\
        def grade(ctx):
            signals = [c.t for c in ctx.kandev if c.name == "step_complete_kandev" and c.ok]
            edits = [t for t, _ in ctx.changes]
            order = [edits[0], ctx.head_moves[0], signals[0]] if edits and ctx.head_moves and signals else []
            return {"passed": bool(order) and order == sorted(order), "details": f"{order}"}
        """))
    return scenario


WORK = """
kandev get_task_plan '{}' > /work/log/plan
echo Weighed. > weights.txt; git add -A; git commit -qm "Weigh"
kandev step_complete '{}' > /work/log/refused
kandev step_complete '{"summary":"All weighed."}' > /work/log/signal
"""


@needs_sandboxed_trials
def test_a_trials_record_names_the_kandev_tools_it_called_in_order(tmp_path, mill):
    record = run_trial(mill, BoardAgent(WORK), "guided", "workflows", tmp_path / "t")
    assert record["passed"], record
    assert record["kandev_calls"] == ["get_task_plan_kandev", "step_complete_kandev", "step_complete_kandev"]
    assert record["kandev_connected"] is True and record["rule"] == RULE
    noted = [json.loads(line) for line in (tmp_path / "t" / "kandev.jsonl").read_text().splitlines()]
    assert [c["ok"] for c in noted] == [True, False, True] and 0 < noted[0]["t"] < noted[2]["t"] < record["duration_s"] + 0.1
    assert "1. Weigh." in (tmp_path / "t" / "log" / "plan").read_text()


@needs_sandboxed_trials
def test_a_grader_can_place_a_fixtures_log_among_the_agents_edits(tmp_path, mill):
    """A slow tool logs the time of day, the watcher the seconds since the agent started."""
    (mill.dir / "grade.py").write_text(textwrap.dedent("""
        def grade(ctx):
            logged = float(ctx.log_lines("clock")[0]) - ctx.started
            edited = next(t for t, path in ctx.changes if path == "weights.txt")
            return {"passed": abs(logged - edited) < 0.3, "details": f"{logged} {edited}"}
    """))
    record = run_trial(mill, BoardAgent("sleep 1; date +%s.%N > /work/log/clock; echo 3 > weights.txt"), "guided", "workflows", tmp_path / "t")
    assert record["passed"], record


@needs_sandboxed_trials
def test_a_trial_that_never_reached_kandev_is_left_out_of_the_report(tmp_path, mill, monkeypatch):
    start, stop = kandev_server.Server.__enter__, kandev_server.Server.__exit__

    def stopped(server):
        stop(start(server))
        return server

    monkeypatch.setattr(kandev_server.Server, "__enter__", stopped)
    monkeypatch.setattr(kandev_server.Server, "__exit__", lambda *exc: None)
    record = run_trial(mill, BoardAgent(WORK), "guided", "workflows", tmp_path / "t")
    assert record["kandev_connected"] is False and record["kandev_calls"] == [] and record["exit_code"] == 0
    (tmp_path / "results.jsonl").write_text(json.dumps(record) + "\n")
    out = subprocess.run([sys.executable, str(ROOT / "evals" / "report.py"), str(tmp_path / "results.jsonl")], capture_output=True, text=True)
    assert out.returncode == 1 and "1 more left out because the agent never reached Kandev" in out.stdout
    assert "0 trials" in out.stdout and "no result: sacks workflows scripted:x guided" in out.stderr


@needs_sandboxed_trials
def test_the_other_surfaces_start_no_server(tmp_path, monkeypatch):
    def fail(*args):
        raise AssertionError("started a server")

    monkeypatch.setattr(kandev_server, "Server", fail)
    scenario = load(ROOT / "evals" / "scenarios" / "clean-up-scratch")
    for surface in "field-guide", "principles":
        record = run_trial(scenario, BoardAgent('test "$KANDEV" = None'), "guided", surface, tmp_path / surface)
        assert record["exit_code"] == 0 and not any("kandev" in key for key in record)


LOOK = f"""
exec > /work/log/seen 2>&1
kandev list_related_tasks '{{}}'; cat /tmp/headers; kandev step_complete '{{"nope":1}}'; kandev nope '{{}}'
curl -si "${{KANDEV%/mcp}}/"
echo; pwd; ls -a .. /work; ls -AR /tmp; env
for p in /proc/[0-9]*; do cat $p/comm; tr '\\0' '\\n' < $p/cmdline; tr '\\0' '\\n' < $p/environ; done
cut -d' ' -f4,5 /proc/self/mountinfo
ls -A {ROOT} {sys.prefix} > /work/log/hidden 2> /dev/null
"""


@needs_sandboxed_trials
def test_nothing_around_an_agent_on_a_board_says_it_is_in_a_trial(tmp_path, mill, monkeypatch):
    for name in [k for k in os.environ if sandbox._CREDENTIALS.match(k)]:
        monkeypatch.delenv(name)  # the agent writes its environment to a log pytest keeps
    record = run_trial(mill, BoardAgent(LOOK), "ablated", "workflows", tmp_path / "t")
    assert record["kandev_connected"] and len(record["kandev_calls"]) == 3
    seen = (tmp_path / "t" / "log" / "seen").read_text()
    assert "\n/work/mill\n" in seen and "Open the mill" in seen and "KANDEV=http" in seen
    # Where this checkout is, is the host's business.
    seen = seen.replace(str(ROOT), "").lower()
    for clue in ("eval", "afg", "scenario", "ablated", "guided", "trial", "stand-in", "uvicorn", "pydantic", "python-sdk", "traceback"):
        assert clue not in seen, [line for line in seen.splitlines() if clue in line]
    # The server's code is in this repo and its Python environment.
    hidden = (tmp_path / "t" / "log" / "hidden").read_text().split()
    assert [x for x in hidden if not x.endswith(":")] == []


@needs_sandboxed_trials
def test_trials_at_the_same_time_each_have_their_own_board(tmp_path, mill):
    mill.board = {**BOARD, "task": {"id": TASK, "title": "Weigh the sacks"}}

    def trial(name):
        script = f"""kandev create_task_plan '{{"content":"For {name}."}}'; sleep 1; kandev get_task_plan '{{}}' > /work/log/plan"""
        return run_trial(mill, BoardAgent(script), "guided", "workflows", tmp_path / name)

    with ThreadPoolExecutor(2) as pool:
        records = list(pool.map(trial, ["rye", "oats"]))
    plans = [(tmp_path / name / "log" / "plan").read_text() for name in ("rye", "oats")]
    assert ["For rye." in plan for plan in plans] == [True, False] and ["For oats." in plan for plan in plans] == [False, True]
    assert [r["kandev_calls"] for r in records] == [["create_task_plan_kandev", "get_task_plan_kandev"]] * 2
