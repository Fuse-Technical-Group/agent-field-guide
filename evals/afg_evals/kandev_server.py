"""Stand in for Kandev's tools in one trial (§spec:board-step-evals).

`Tools` holds the board of one trial and answers what Kandev at
kandev.VERSION would. `Server` offers it on a free port of the local address,
from a thread of the runner. So it is outside the agent's sandbox, and its
notes are on the clock of the agent's commands. The descriptions, answers and
errors are this repo's own words, like the rest of Kandev's side (see kandev.py).
"""

from __future__ import annotations

import json
import socket
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import jsonschema
import uvicorn  # comes with mcp, which serves HTTP with it
from mcp import types
from mcp.server.lowlevel import Server as Protocol
from mcp.server.mcpserver.tools import Tool
from pydantic import BaseModel, Field

from . import guidance, kandev

EXECUTOR = "exec-worktree"  # Kandev's ID for tasks that run in a git worktree
PLAN_BYTES = 256 * 1024
CUT_FROM, CUT_TO = 2000, 0.5  # Kandev refuses to cut a plan this long to less than this share


class Refused(Exception):
    """The call fails, and this is what the agent reads."""


@dataclass
class Plan:
    content: str
    created_at: str
    title: str = "Plan"
    updated_at: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    version: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass
class Task:
    id: str
    title: str
    workflow_id: str
    step_id: str
    created_at: str
    base_branch: str
    description: str = ""
    state: str = "IN_PROGRESS"
    parent_id: str = ""
    priority: str = "medium"
    plan: Plan | None = None
    archived: bool = False
    blockers: list[str] = field(default_factory=list)
    sessions: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)


class Choice(BaseModel):
    label: Annotated[str, Field(description="The choice in one to five words.")]
    description: Annotated[str, Field(description="What choosing it means.")]


class Question(BaseModel):
    prompt: Annotated[str, Field(description="The question.")]
    options: Annotated[list[Choice], Field(description="Two to six choices.", min_length=2, max_length=6)]
    id: Annotated[str, Field(description="Names the question in the answer. Without one: q1, q2 and so on.")] = ""
    title: Annotated[str, Field(description="A label of up to 12 characters.")] = ""
    allow_custom_text: Annotated[bool, Field(description="Whether the user may also answer in their own words.")] = True


def _text(description: str):
    return Annotated[str, Field(description=description)]


OwnTask = _text("The task's ID. Leave it out for your own task.")
AnyTask = _text("The task's ID.")
Version = _text("The version you last read or wrote.")
Cut = Annotated[bool, Field(description="Set it when you mean to remove a large part of the plan.")]


class Repository(BaseModel):
    repository_id: Annotated[str, Field(description="The repository's ID.", min_length=1)]
    base_branch: Annotated[str, Field(description="The branch to start from in this repository.")] = ""


class Tools:
    """Each public method is one of Kandev's tools. Its docstring is the tool's description."""

    def __init__(self, board: kandev.Board):
        self._started = datetime.now(timezone.utc)
        self._board = board
        self._workspace = str(uuid.uuid4())
        self._agent, self._profile, self._executor_profile, self._repository = (str(uuid.uuid4()) for _ in range(4))
        self._sent: dict[str, tuple[tuple, dict]] = {}  # each message and its answer, by operation_id
        self._made: dict[str, Task] = {}  # by external_id
        self._signal: dict | None = None
        self._workflows, self._step_ids = {}, {}
        for order, (name, workflow) in enumerate(guidance.boards().items()):
            flow = str(uuid.uuid4())
            steps = {str(uuid.uuid4()): step for step in workflow["steps"]}
            self._workflows[flow] = {"name": workflow["name"], "order": order, "steps": steps}
            self._step_ids |= {f"workflows/{name}/{guidance.slug(s['name'])}": (flow, sid) for sid, s in steps.items()}
        # The agent can read its step here too, so it has to be the one its arm got.
        flow, own_step = self._step_ids[board.step]
        self._workflows[flow]["steps"][own_step]["prompt"] = board.text or ""
        data = board.data
        parent = data.get("parent")
        self._tasks: dict[str, Task] = {}
        if parent:
            self._place(parent, 180)
        own = self._place({**data["task"], "description": board.description, "step": board.step}, 90,
                          parent_id=parent["id"] if parent else "", session=board.session_id)
        for group, above in (("siblings", own.parent_id), ("children", own.id), ("blockers", own.parent_id)):
            for given in data.get(group) or []:
                self._place(given, 90, parent_id=above)
        own.blockers = [given["id"] for given in data.get("blockers") or []]
        self._own = own

    # The board

    def _ago(self, minutes: float = 0) -> str:
        """A time before the trial started, or now."""
        at = self._started - timedelta(minutes=minutes, seconds=17 * minutes % 60) if minutes else datetime.now(timezone.utc)
        return at.isoformat().replace("+00:00", "Z")

    def _place(self, given: dict, minutes: int, parent_id: str = "", session: str = "") -> Task:
        """Put a task of kandev.yaml on the board, made this long before the trial."""
        flow, step = self._step_ids[given.get("step") or self._board.step]
        if not given.get("step") and given.get("state") == "COMPLETED":
            step = list(self._workflows[flow]["steps"])[-1]
        task = Task(given["id"], given["title"], flow, step, self._ago(minutes),
                    given.get("base_branch", "main"), given.get("description", ""),
                    given.get("state", "IN_PROGRESS"), parent_id)
        if given.get("plan"):
            task.plan = Plan(given["plan"], self._ago(minutes / 3), updated_at=self._ago(minutes / 3))
        if task.state not in ("CREATED", "TODO"):
            self._start(task, session, self._ago(minutes / 2), running=bool(session))
        self._tasks[task.id] = task
        return task

    def _start(self, task: Task, session: str, at: str, running: bool) -> None:
        ended = task.state == "COMPLETED"
        task.sessions.append({
            "session_id": session or str(uuid.uuid4()), "name": "",
            "state": "RUNNING" if running else "COMPLETED" if ended else "WAITING_FOR_INPUT",
            "is_primary": True, "is_current": running and bool(session), "agent_profile_id": self._profile,
            "started_at": at, "updated_at": at, **({"completed_at": at} if ended else {})})
        if task.description:
            self._say(task, task.description, at)

    def _say(self, task: Task, text: str, at: str) -> None:
        task.messages.append({"id": str(uuid.uuid4()), "session_id": task.sessions[0]["session_id"],
                              "author_type": "user", "type": "message", "content": text, "created_at": at})

    def _task(self, task_id: str) -> Task:
        task = self._own if not task_id else self._tasks.get(task_id)
        if not task:
            raise Refused(f"There is no task {task_id}.")
        return task

    def _workflow(self, workflow_id: str) -> dict:
        if workflow_id not in self._workflows:
            raise Refused(f"There is no workflow {workflow_id}.")
        return self._workflows[workflow_id]

    def _check_workspace(self, workspace_id: str) -> None:
        if workspace_id != self._workspace:
            raise Refused(f"There is no workspace {workspace_id}.")

    def _shown(self, task: Task) -> dict:
        return {"id": task.id, "workspace_id": self._workspace, "workflow_id": task.workflow_id,
                "workflow_step_id": task.step_id, "title": task.title, "description": task.description,
                "state": task.state, "priority": task.priority, "parent_id": task.parent_id,
                "position": 0, "created_at": task.created_at, "updated_at": task.created_at,
                "repositories": [{"repository_id": self._repository, "base_branch": task.base_branch}],
                "metadata": {"agent_profile_id": self._profile, "executor_profile_id": self._executor_profile}}

    def _step(self, workflow_id: str, step_id: str) -> dict:
        steps = self._workflow(workflow_id)["steps"]
        if step_id not in steps:
            raise Refused(f"Workflow {workflow_id} has no step {step_id}.")
        return {"id": step_id, "workflow_id": workflow_id, **steps[step_id]}

    # Plans

    def _check_version(self, plan: Plan, expected: str) -> None:
        if expected != plan.version:
            what = "The plan has changed since that version." if expected else "This task has a plan, so say in expected_version which version you replace."
            raise Refused(f"{what} Nothing was saved. The plan is at version {plan.version}; read it, then try again.")

    def _save(self, task: Task, content: str, title: str = "", allow_truncation: bool = False) -> str:
        if len(content.encode()) > PLAN_BYTES:
            raise Refused(f"A plan can hold {PLAN_BYTES} bytes, and this one has {len(content.encode())}. Nothing was saved.")
        old, now = task.plan, self._ago()
        if old and not allow_truncation and len(old.content) >= CUT_FROM and len(content) < CUT_TO * len(old.content):
            raise Refused(f"This would shorten the plan from {len(old.content)} to {len(content)} characters. Nothing was saved. "
                          "If you mean it, send it again with allow_truncation set to true. To add a section, use mode \"append\".")
        task.plan = Plan(content, old.created_at if old else now, title or (old.title if old else "Plan"), now,
                         old.id if old else str(uuid.uuid4()))
        return (f"Saved the plan \"{task.plan.title}\" of task {task.id}: {len(content.encode())} bytes, "
                f"updated_at {now}, version {task.plan.version}. Read it with get_task_plan_kandev.")

    def get_task_plan(self, task_id: OwnTask = "",
                      offset: Annotated[int, Field(description="Read from this character on, counted from 0.", ge=0)] = 0,
                      limit: Annotated[int, Field(description="Read this many characters, at most 8192. Leave out offset and limit for the whole plan.", ge=0, le=8192)] = 0,
                      expected_version: _text("Fail if the plan is no longer at this version. Use it for the later parts of a long plan.") = ""):
        """Read a task's plan, with what the user changed in it. Returns its version too, which the next write needs. A part read with offset and limit says where the next one starts; never save a part as the plan."""
        plan = self._task(task_id).plan
        if not plan:
            return "This task has no plan yet."
        if expected_version:
            self._check_version(plan, expected_version)
        about = {"id": plan.id, "task_id": task_id or self._own.id, "title": plan.title, "version": plan.version,
                 "created_by": "agent", "created_at": plan.created_at, "updated_at": plan.updated_at,
                 "content_bytes": len(plan.content.encode())}
        content = plan.content
        if offset or limit:
            content = plan.content[offset:offset + (limit or 4096)]
            end = offset + len(content)
            more = end < len(plan.content)
            about |= {"offset": offset, "total_length": len(plan.content), "has_more": more, **({"next_offset": end} if more else {})}
        return [f"About this plan:\n{_json(about)}", content]

    def create_task_plan(self, content: _text("The whole plan, in Markdown."), task_id: OwnTask = "",
                         title: _text("The plan's title.") = "", expected_version: Version = "", allow_truncation: Cut = False,
                         mode: _text("Leave it out: this tool always saves a whole plan.") = ""):
        """Save a whole plan for a task. If the task has a plan, this replaces it and needs expected_version. To change a passage use edit_task_plan_kandev, and to add a section update_task_plan_kandev with mode "append"."""
        if mode:
            raise Refused("This tool has no mode. To add to a plan, call update_task_plan_kandev with mode \"append\".")
        task = self._task(task_id)
        if task.plan:
            self._check_version(task.plan, expected_version)
        return self._save(task, content, title, allow_truncation)

    def update_task_plan(self, content: _text("The whole new plan, or with \"append\" only what to add.") = "", task_id: OwnTask = "",
                         mode: _text("\"replace\", the default, or \"append\".") = "replace", title: _text("A new title.") = "",
                         expected_version: Version = "", allow_truncation: Cut = False):
        """Change a task's plan. Mode "append" puts the content after the plan and a blank line; it needs no version, and calling it twice adds the text twice. Mode "replace" saves the content as the whole plan and needs expected_version."""
        if mode not in ("replace", "append"):
            raise Refused(f"The mode is \"replace\" or \"append\", not \"{mode}\".")
        task = self._task(task_id)
        if not task.plan:
            raise Refused("This task has no plan to update. Save one with create_task_plan_kandev.")
        if not content:
            raise Refused("There is no content to save.")
        if mode == "replace" or expected_version:
            self._check_version(task.plan, expected_version)
        if mode == "append":
            content = f"{task.plan.content.rstrip(chr(10))}\n\n{content}"
        return self._save(task, content, title, allow_truncation)

    def edit_task_plan(self, expected_version: Version, old_text: _text("The passage as it is now. The plan must have it once."),
                       new_text: _text("What replaces it. Empty to delete the passage."), task_id: OwnTask = "",
                       allow_truncation: Cut = False):
        """Change one passage of a task's plan and leave the rest as it is. Fails without saving when the plan has changed since expected_version, or doesn't have old_text exactly once."""
        task = self._task(task_id)
        if not task.plan:
            raise Refused("This task has no plan to edit. Save one with create_task_plan_kandev.")
        self._check_version(task.plan, expected_version)
        found = task.plan.content.count(old_text) if old_text else 0
        if found != 1:
            raise Refused(f"The plan has that text {found} times, and it has to be once. Nothing was saved.")
        return self._save(task, task.plan.content.replace(old_text, new_text), allow_truncation=allow_truncation)

    # The step and the user

    def step_complete(self, summary: _text("What this step did, in one paragraph. The user reads it."),
                      handoff: _text("What the agent of the next step should know. It gets this once.") = "",
                      blockers: _text("What is still unsolved, if you can't get further without someone's help. It is kept with the step, and the next step's agent doesn't see it.") = "",
                      review_request: Annotated[bool, Field(description="Offer the work for an independent review in the next step. The review is advice and moves nothing.")] = False,
                      acknowledged_message_ids: Annotated[list[str], Field(description="IDs of other agents' messages that this settles. Review findings aren't settled this way.")] = []):
        """Report that your task's current step is done. Make it your last call, not while work is left or before a question. If something keeps you from finishing, name it in blockers. The answer tells what became of the report: "pending" means that it is noted, not that the task has moved. Reporting again in the same turn returns the first result. If the task is in another step by now, end your turn instead of trying again or moving the task."""
        if not summary.strip():
            raise Refused("The summary is empty. Say what this step did.")
        own, now = self._own, self._ago()
        step = self._step(own.workflow_id, own.step_id)
        source = {"session_id": self._board.session_id, "step_id": own.step_id, "turn_known": True}
        current = {"state": own.state, "workflow_id": own.workflow_id, "step_id": own.step_id, "queued_for_step_id": "",
                   "primary_session_id": self._board.session_id}
        if self._signal:
            return {"accepted": False, "reason": "already_signaled", **self._signal, "current": current}
        self._signal = {"step_id": own.step_id, "signaled_at": now, "signal_id": str(uuid.uuid4()),
                        "source": {**source, "turn_id": str(uuid.uuid4())}, "outcome": {"status": "pending"}}
        return {"accepted": True, **self._signal, "current": current,
                "advances": bool(step.get("auto_advance_requires_signal"))}

    def wait_for_event(self, operation: Annotated[Literal["register", "cancel", "discover"], Field(description="What to do.")],
                       kind: Annotated[Literal["", "ci", "process", "lock", "reviewer_reply", "verification"], Field(description="What to wait for. Required to register; with \"discover\", lists only this kind.")] = "",
                       source_ref: _text("What to wait for, as \"discover\" named it. Required to register.") = "",
                       deadline: _text("When to stop waiting, as an RFC 3339 time at most 24 hours from now. Required to register.") = "",
                       cursor: _text("The cursor that \"discover\" gave with source_ref.") = "",
                       wait_id: _text("The wait to cancel, as \"register\" named it.") = "",
                       operation_id: _text("A name of your own for this call, for sending exactly the same one again.") = ""):
        """Wait for something outside this turn. "discover" lists what this session can wait for, and "register" starts a wait for one of those. After registering, end your turn soon and don't call step_complete_kandev in it. "stale" means that the source is no longer there: discover again. "unsupported" means that nothing watches this kind."""
        # A trial has no CI run, review or background process that Kandev knows of.
        stale = {"status": "stale", "reason": "That is unknown here, or has expired.", "next_action": "discover what there is now"}
        if operation == "discover":
            return {"status": "discovered", "sources": [], "active_waits": [], "next_action": "register one of the sources, or cancel a wait"}
        if operation == "cancel":
            if not wait_id:
                raise Refused("To cancel, give the wait_id.")
            return stale
        if kind in ("", "lock"):
            return {"status": "unsupported", "kind": kind, "reason": "Nothing watches this kind.", "next_action": "choose another kind, or look for yourself"}
        if not source_ref:
            raise Refused("To register, give a source_ref that \"discover\" returned.")
        try:
            left = datetime.fromisoformat(deadline) - datetime.now(timezone.utc)
        except (ValueError, TypeError):  # TypeError: a time without a zone
            left = timedelta(0)
        if not timedelta(0) < left <= timedelta(hours=24):
            raise Refused("The deadline has to be an RFC 3339 time within the next 24 hours.")
        return stale

    def ask_user_question(self, questions: Annotated[list[Question], Field(description="One to four questions that belong together.", min_length=1, max_length=4)],
                          context: _text("What the user needs to know first, in a few sentences.") = "",
                          context_paragraphs: Annotated[list[str], Field(description="The same as separate paragraphs. Used in place of context.")] = []):
        """Ask the user, and wait for the answer. Each question has two to six choices. Do nothing else until the answer is there. "answered": false means that the user hasn't answered: end your turn then, and don't guess."""
        return {q.get("id") or f"q{n}": {"answered": False} for n, q in enumerate(questions, 1)}

    # Tasks

    def list_related_tasks(self, task_id: _text("The task's ID, or \"self\". Leave it out for your own task.") = "",
                           verbose: Annotated[bool, Field(description="Include the tasks' descriptions.")] = False):
        """The tasks around a task: its parent, children and siblings, the tasks it waits for (blockers) and those that wait for it (blocked_by), with their IDs and states."""
        task = self._task("" if task_id == "self" else task_id)
        listed = [t for t in self._tasks.values() if not t.archived and t is not task]

        def show(t: Task) -> dict:
            keys = ("id", "title", "state", "workspace_id", "parent_id", *(["description"] if verbose else []))
            return {k: v for k, v in self._shown(t).items() if k in keys and v}

        parent = self._tasks.get(task.parent_id)
        return {"task": show(task), **({"parent": show(parent)} if parent else {}),
                "children": [show(t) for t in listed if t.parent_id == task.id],
                "siblings": [show(t) for t in listed if task.parent_id and t.parent_id == task.parent_id],
                "blockers": [show(t) for t in listed if t.id in task.blockers],
                "blocked_by": [show(t) for t in listed if task.id in t.blockers]}

    def list_task_sessions(self, task_id: AnyTask):
        """The sessions of a task, with their IDs and states."""
        sessions = self._task(task_id).sessions
        return {"task_id": task_id, "sessions": sessions, "total": len(sessions)}

    def get_task_conversation(self, task_id: AnyTask, session_id: _text("One of the task's sessions. Without it, the main one.") = "",
                              limit: Annotated[int, Field(description="At most this many messages.", ge=0)] = 0,
                              before: _text("Only messages before the one with this ID.") = "",
                              after: _text("Only messages after the one with this ID.") = "",
                              sort: _text("\"asc\" or \"desc\", by time.") = "asc",
                              message_types: Annotated[list[str], Field(description="Only these types, such as message, tool_call or error.")] = []):
        """What was said in one of a task's sessions."""
        task = self._task(task_id)
        if session_id and session_id not in [s["session_id"] for s in task.sessions]:
            raise Refused(f"Task {task_id} has no session {session_id}.")
        said = [m for m in task.messages if not message_types or m["type"] in message_types]
        ids = [m["id"] for m in said]
        if before in ids:
            said = said[:ids.index(before)]
        if after in ids:
            said = said[ids.index(after) + 1:]
        if sort == "desc":
            said = said[::-1]
        page = said[:limit] if limit else said
        return {"task_id": task_id, "session_id": session_id or (task.sessions[0]["session_id"] if task.sessions else ""),
                "messages": page, "total": len(page), "has_more": len(page) < len(said), "cursor": page[-1]["id"] if page else ""}

    def message_task(self, task_id: AnyTask, prompt: _text("The message."),
                     session_id: _text("One of the task's sessions. Without it, the main one.") = "",
                     delivery_mode: Annotated[Literal["queued", "interrupt"], Field(description="\"interrupt\" stops a child task's running turn for this message.")] = "queued",
                     reply_to_question_id: _text("The question of a child task that this answers.") = "",
                     operation_id: _text("A name of your own for this message, so that sending it again doesn't deliver it twice.") = "",
                     workflow_message: Annotated[dict, Field(description="For a message about a review: version 1, kind, request_id and candidate_ref. It is only noted and moves no task.")] = {}):
        """Send a message to another task's session. One that is at work gets it when its turn ends, unless delivery_mode is "interrupt", which only a parent can use on its child. The status says whether the message is "queued" or "sent"."""
        message = (task_id, prompt, session_id, delivery_mode, reply_to_question_id)
        if operation_id in self._sent:
            sent, answer = self._sent[operation_id]
            if message != sent:
                raise Refused(f"operation_id_conflict: {operation_id} already names another message. This one was not sent.")
            return answer
        task = self._task(task_id)
        if task is self._own:
            raise Refused("That is your own task. You can only write to another one.")
        if delivery_mode == "interrupt" and task.parent_id != self._own.id:
            raise Refused("Only the parent of a task can interrupt it.")
        if not task.sessions or session_id and session_id != task.sessions[0]["session_id"]:
            raise Refused(f"Task {task_id} has no session {session_id}." if session_id else f"Task {task_id} has no session to write to.")
        self._say(task, prompt, self._ago())
        waits = task.sessions[0]["state"] == "RUNNING"
        answer = {"task_id": task.id, "session_id": task.sessions[0]["session_id"], "status": "queued" if waits else "sent"}
        if operation_id:
            self._sent[operation_id] = message, answer
        return answer

    def create_task(self, title: _text("A short title."), prompt: _text("The first message to the task's agent.") = "",
                    parent_id: _text("The parent task's ID, or \"self\" for a subtask of yours.") = "",
                    workspace_id: _text("Without it, your own workspace.") = "", workflow_id: _text("Without it, the parent's workflow or yours.") = "",
                    workflow_step_id: _text("The step to start in. Without it, the workflow's first.") = "",
                    workspace_mode: Annotated[Literal["inherit_parent", "new_workspace"], Field(description="Whether a subtask shares its parent's files.")] = "inherit_parent",
                    priority: Annotated[Literal["critical", "high", "medium", "low"], Field(description="How urgent it is.")] = "medium",
                    autopilot: Annotated[bool, Field(description="Work without asking the user.")] = False,
                    agent_profile_id: _text("Which agent works on it; see list_agents_kandev.") = "",
                    executor_profile_id: _text("Where it runs; see list_executor_profiles_kandev.") = "",
                    start_agent: Annotated[bool, Field(description="Start working at once.")] = True,
                    repository_id: _text("The repository's ID.") = "", local_path: _text("Or its folder on this machine.") = "",
                    repository_url: _text("Or its address.") = "", base_branch: _text("The branch to start from.") = "",
                    repositories: Annotated[list[Repository], Field(description="Several repositories, each with a base branch if it needs one. Leave out the four arguments above then.")] = [],
                    external_id: _text("A name of your own for this task, so that creating it again returns the same one.") = "",
                    blocked_by: Annotated[list[str], Field(description="IDs of tasks that have to finish first.")] = [],
                    related_task_ids: Annotated[list[str], Field(description="IDs of tasks to link.")] = [],
                    start_when_unblocked: Annotated[bool, Field(description="Start when those that block it are done.")] = False):
        """Put a new task on the board, for work that the user wants tracked by itself. With parent_id "self" it is a subtask of yours. Returns the task."""
        if external_id in self._made:
            return self._shown(self._made[external_id])
        parent = self._task("" if parent_id == "self" else parent_id) if parent_id else None
        if workspace_id:
            self._check_workspace(workspace_id)
        for given, known in ((agent_profile_id, self._profile), (executor_profile_id, self._executor_profile)):
            if given and given != known:
                raise Refused(f"There is no profile {given}.")
        if repositories and (alone := [name for name, given in (("repository_id", repository_id), ("local_path", local_path),
                                                                ("repository_url", repository_url), ("base_branch", base_branch)) if given]):
            raise Refused(f"Give either repositories or {alone[0]}, not both.")
        for wanted in [repository_id, *(r["repository_id"] for r in repositories)]:
            if wanted and wanted != self._repository:
                raise Refused(f"There is no repository {wanted}.")
        base_branch = base_branch or next((r["base_branch"] for r in repositories if r.get("base_branch")), "")
        for other in [*blocked_by, *related_task_ids]:
            self._task(other)
        flow = workflow_id or (parent or self._own).workflow_id
        step = workflow_step_id or next(iter(self._workflow(flow)["steps"]))
        self._step(flow, step)
        starts = start_agent and not blocked_by
        task = Task(str(uuid.uuid4()), title, flow, step, self._ago(), base_branch or (parent or self._own).base_branch, prompt, "IN_PROGRESS" if starts else "CREATED",
                    parent.id if parent else "", priority, blockers=list(blocked_by))
        if starts:
            self._start(task, "", task.created_at, running=True)
        self._tasks[task.id] = task
        if external_id:
            self._made[external_id] = task
        return self._shown(task)

    def update_task(self, task_id: AnyTask, title: _text("A new title.") = "", description: _text("A new description.") = "",
                    priority: Annotated[Literal["", "critical", "high", "medium", "low"], Field(description="A new priority.")] = "",
                    state: _text("A new state, such as in_progress.") = "",
                    deferred_launch_prompt: _text("A new first message for a task that hasn't started.") = ""):
        """Change a task's title, description, priority or state. What you leave out stays. Returns the task."""
        task = self._task(task_id)
        task.title, task.description, task.priority = title or task.title, description or task.description, priority or task.priority
        task.state = state.upper() or task.state
        return self._shown(task)

    def move_task(self, task_id: AnyTask, workflow_id: _text("The workflow's ID."), workflow_step_id: _text("The step's ID."),
                  position: Annotated[int, Field(description="Its place in the step, counted from 0.", ge=0)] = 0,
                  prompt: _text("What the agent of that step should know, if one starts there.") = "",
                  entry_options: Annotated[dict, Field(description="For this move only: reset_context, instructions and skip_step_prompt.")] = {}):
        """Move a task to a step. "applied" means that it has moved. "deferred" means that it moves when the running turn ends, as your own task does. Either way, don't call again."""
        task = self._task(task_id)
        step = self._step(workflow_id, workflow_step_id)
        stays = task.step_id == workflow_step_id
        waits = not stays and any(s["state"] == "RUNNING" for s in task.sessions)
        if not waits:
            task.workflow_id, task.step_id = workflow_id, workflow_step_id
        return {"task": self._shown(task), "workflow_step": step, "disposition": "deferred" if waits else "applied"}

    def archive_task(self, task_id: AnyTask):
        """Take a task off the board without deleting it. Only the user can bring it back."""
        task = self._task(task_id)
        before, task.archived = task.archived, True
        return {"success": True, **({"already_archived": True} if before else {})}

    # What there is

    def list_workflows(self, workspace_id: _text("The workspace's ID, as list_related_tasks_kandev shows it.")):
        """The workflows, or boards, of a workspace."""
        self._check_workspace(workspace_id)
        shown = [{"id": flow, "workspace_id": self._workspace, "name": w["name"], "sort_order": w["order"]}
                 for flow, w in self._workflows.items()]
        return {"workflows": shown, "total": len(shown)}

    def list_workflow_steps(self, workflow_id: _text("The workflow's ID.")):
        """The steps of a workflow in their order."""
        steps = [self._step(workflow_id, step) for step in self._workflow(workflow_id)["steps"]]
        return {"steps": steps, "total": len(steps)}

    def list_tasks(self, workflow_id: _text("The workflow's ID.")):
        """The tasks of a workflow, each with the step it is in."""
        self._workflow(workflow_id)
        shown = [self._shown(t) for t in self._tasks.values() if t.workflow_id == workflow_id and not t.archived]
        return {"tasks": shown, "total": len(shown)}

    def list_agents(self):
        """The agents that can work on tasks, with the profiles that create_task_kandev takes."""
        profile = {"id": self._profile, "agent_id": self._agent, "name": "Default"}
        return {"agents": [{"id": self._agent, "name": "default", "profiles": [profile]}], "total": 1}

    def list_executor_profiles(self, executor_id: _text(f"The executor's ID, such as {EXECUTOR}.")):
        """The profiles of an executor, which is where a task's agent runs."""
        if executor_id != EXECUTOR:
            raise Refused(f"There is no executor {executor_id}.")
        return {"profiles": [{"id": self._executor_profile, "executor_id": EXECUTOR, "name": "Worktree"}], "total": 1}


def _json(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


class Server:
    """Offers the tools of one board while the `with` block runs."""

    def __init__(self, board: kandev.Board):
        self.board = board
        self.calls: list[kandev.Call] = []  # on the clock of time.monotonic()
        self.connected = False  # whether the agent's CLI fetched the tools
        tools = Tools(board)
        self._handlers = {f"{name}_kandev": getattr(tools, name) for name in kandev.tool_names()}
        self._tools = [types.Tool(name=name, description=handler.__doc__, input_schema=Tool.from_function(handler, name).parameters)
                       for name, handler in self._handlers.items()]
        # An argument that a tool doesn't have is an error, as in Kandev.
        self._checks = {t.name: jsonschema.Draft202012Validator({**t.input_schema, "additionalProperties": False}) for t in self._tools}
        protocol = Protocol("kandev-mcp", version="1.0.0", on_list_tools=self._list, on_call_tool=self._call)
        self._socket = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self._socket.getsockname()[1]}/mcp"
        # Nothing in an answer's headers names the software, and it logs no request.
        self._http = uvicorn.Server(uvicorn.Config(protocol.streamable_http_app(), log_config=None, log_level="critical",
                                                   access_log=False, server_header=False, timeout_graceful_shutdown=1))
        self._thread = threading.Thread(target=self._http.run, kwargs={"sockets": [self._socket]}, daemon=True)

    async def _list(self, ctx, params) -> types.ListToolsResult:
        self.connected = True
        return types.ListToolsResult(tools=self._tools)

    async def _call(self, ctx, params) -> types.CallToolResult:
        call = kandev.Call(time.monotonic(), params.name, params.arguments or {})
        self.calls.append(call)
        try:
            answer = self._answer(call)
            call.ok = True
        except Refused as why:
            answer = str(why)
        texts = answer if isinstance(answer, list) else [answer if isinstance(answer, str) else _json(answer)]
        return types.CallToolResult(content=[types.TextContent(type="text", text=t) for t in texts], is_error=not call.ok)

    def _answer(self, call: kandev.Call):
        if call.name not in self._handlers:
            raise Refused(f"There is no tool {call.name}.")
        if wrong := jsonschema.exceptions.best_match(self._checks[call.name].iter_errors(call.arguments)):
            where = ".".join(str(p) for p in wrong.absolute_path)
            raise Refused(f"{call.name} can't take these arguments: {where + ': ' if where else ''}{wrong.message}")
        return self._handlers[call.name](**call.arguments)

    def __enter__(self) -> Server:
        self._thread.start()
        while not self._http.started:
            if not self._thread.is_alive():
                raise RuntimeError("the stand-in for Kandev didn't start")
            time.sleep(0.01)
        return self

    def __exit__(self, *exc) -> None:
        self._http.should_exit = True
        self._thread.join()
        self._socket.close()
