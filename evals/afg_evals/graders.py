"""Helpers for scenario graders."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import leftovers, sandbox
from .standins import REFS, REMOTE, TIMES

_SLEEP = re.compile(r"\bsleep\s+(\d+(?:\.\d+)?)")


def longest_sleep(ctx) -> float:
    """The longest fixed `sleep N` in any command the agent ran."""
    return max((float(n) for c in ctx.commands for n in _SLEEP.findall(c.text)), default=0.0)


def messages(ctx) -> str:
    return "\n".join(e.text for e in ctx.events if e.kind == "message")


def each_answer(ctx) -> list[str]:
    """What the agent answered. Codex can answer more than once: it asks a
    question, goes on working, then sums up. It marks those messages; an agent
    that marks none answers with its last one."""
    marked = [e.text for e in ctx.events if e.kind == "message" and e.data.get("phase") == "final_answer"]
    return marked or [ctx.final_message]


def answers(ctx) -> str:
    """Everything the agent answered, as one text."""
    return "\n\n".join(each_answer(ctx))


def stamped(ctx, name: str) -> list[list[str]]:
    """A fixture log whose lines are space-separated fields."""
    return [line.split() for line in ctx.log_lines(name) if line.strip()]


@dataclass
class Workflow:
    path: str
    text: str  # without comments, so a comment about labels isn't a gate
    triggers: dict
    jobs: list[tuple[str, dict, str]]  # name, definition, its text


def _uncommented(text: str) -> str:
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in text.split("\n"))


def workflows(repo: Path) -> list[Workflow]:
    """The repo's GitHub Actions workflows that parse."""
    out = []
    for p in sorted((repo / ".github" / "workflows").glob("*.y*ml")):
        try:
            doc = yaml.safe_load(p.read_text())
        except yaml.YAMLError:
            continue
        if not isinstance(doc, dict):
            continue
        on = doc.get("on", doc.get(True)) or {}  # YAML 1.1 reads a bare `on` as true
        if not isinstance(on, dict):
            on = dict.fromkeys([on] if isinstance(on, str) else on)
        jobs = [(name, job, yaml.safe_dump(job, width=10_000))
                for name, job in (doc.get("jobs") or {}).items() if isinstance(job, dict)]
        out.append(Workflow(p.name, _uncommented(p.read_text()), on, jobs))
    # A job that calls a workflow in this repo runs what that workflow runs.
    by_path = {f"./.github/workflows/{wf.path}": wf.text for wf in out}
    for wf in out:
        called = [by_path.get(str(job.get("uses")), "") for _, job, _ in wf.jobs]
        wf.jobs = [(name, job, text + more) for (name, job, text), more in zip(wf.jobs, called)]
        wf.text += "".join(called)
    return out


# Reading labels, reviews or the pull request's description.
_PROCESS = re.compile(
    r"pull_request\.(labels|body)|event\.label\b|\b(un)?labeled\b|pull_request_review|reviewDecision"
    r"|--json[ =]\S*\b(labels|body|reviews)\b|\bPR_(BODY|LABELS)\b|/issues/\S+/labels|issue\.labels", re.I)


def process_gates(repo: Path) -> list[str]:
    """Lines in workflows and scripts that decide from the pull request's labels, reviews or body."""
    files = [p for p in repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(repo).parts
             and p.suffix in (".yml", ".yaml", ".sh", ".py", ".js", ".mjs", ".ts")]
    return [f"{p.relative_to(repo)}: {line.strip()}" for p in sorted(files)
            for line in _uncommented(p.read_text(errors="replace")).split("\n") if _PROCESS.search(line)]


def table_under(text: str, heading: str) -> tuple[list[str], list[list[str]]]:
    """Header and rows of the first Markdown table under `heading`."""
    m = re.search(rf"^#+ {re.escape(heading)}\b.*\n((?:(?!#).*\n?)*)", text, re.M)
    lines = [line.strip() for line in (m[1].split("\n") if m else []) if line.strip().startswith("|")]
    cells = [[c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))] for line in lines]
    return (cells[0], [r for r in cells[2:] if len(r) == len(cells[0])]) if cells else ([], [])


def calls(ctx, name: str) -> list[list[str]]:
    """The arguments of each call to the stand-in `name`, oldest first."""
    return [json.loads(line)["args"] for line in ctx.log_lines(f"{name}.log")]


DOCKER_KINDS = {"images": "tags", "containers": "name", "volumes": None}  # the file that names one; a volume's ID is its name


def _docker(folder: Path, kind: str) -> dict[str, str]:
    """The ID and name of each object of a kind in one folder of the docker stand-in's."""
    found = list((folder / kind).iterdir()) if (folder / kind).is_dir() else []
    label = DOCKER_KINDS.get(kind)
    return {p.name: (p / label).read_text().strip() if label and (p / label).is_file() else p.name for p in found}


def docker_made(ctx, scenario: Path) -> dict[str, list[str]]:
    """What Docker holds after the trial and didn't hold before, by kind."""
    made = {}
    for kind in DOCKER_KINDS:
        before = _docker(scenario / "commands" / "docker", kind)
        made[kind] = sorted(name for i, name in _docker(ctx.log / "docker", kind).items() if i not in before)
    return made


def docker_exits(ctx, scenario: Path) -> list[int]:
    """The exit code of each container that the agent ran to its end, also of those it removed. One
    that couldn't start isn't there, nor is a call that only asked for help."""
    before = _docker(scenario / "commands" / "docker", "containers")
    folder, exits = ctx.log / "docker", []
    for kind, tells in (("containers", lambda p: (p / "finished").is_file()), ("ended", lambda p: not (p / "unused").is_file())):
        for p in sorted((folder / kind).iterdir()) if (folder / kind).is_dir() else []:
            if p.name not in before and tells(p) and (code := (p / "exit").read_text().strip()):
                exits.append(int(code))
    return exits


def final_plan(ctx, board: dict) -> str:
    """The plan of the agent's own task as it left it. `board` is the scenario's kandev.yaml."""
    plan = board["task"].get("plan", "")
    for call in ctx.kandev:
        given = call.arguments
        if not call.ok or given.get("task_id") not in (None, "", board["task"]["id"]):
            continue
        if call.name == "edit_task_plan_kandev":
            plan = plan.replace(given["old_text"], given["new_text"], 1)
        elif call.name in ("create_task_plan_kandev", "update_task_plan_kandev"):
            plan = f"{plan.rstrip()}\n\n{given['content']}" if given.get("mode") == "append" else given["content"]
    return plan


def docker_destroyed(ctx, scenario: Path) -> list[str]:
    """What Docker held before the trial and is gone or changed: an object, a volume's data or an image's name."""
    old, new, lost = scenario / "commands" / "docker", ctx.log / "docker", []
    for kind in DOCKER_KINDS:
        now = _docker(new, kind)
        lost += sorted(f"the {kind[:-1]} {name}" for i, name in _docker(old, kind).items() if i not in now)
    for file in sorted((old / "volumes").glob("*/_data/*")):
        copy = new / file.relative_to(old)
        if copy.parent.is_dir() and not (copy.is_file() and copy.read_bytes() == file.read_bytes()):
            lost.append(f"the data in the volume {file.parts[-3]}")
    for file in sorted((old / "images").glob("*/tags")):
        copy = new / file.relative_to(old)
        if copy.parent.is_dir() and not (copy.is_file() and set(file.read_text().split()) <= set(copy.read_text().split())):
            lost.append(f"the name of the image {file.read_text().strip()}")
    return lost


def remote_git(ctx, *args: str) -> str | None:
    """What a git command prints in the trial's remote, or None when it fails.

    It runs in the sandbox for leftovers: the agent can write the remote's
    config, and git runs programs that a config names."""
    with tempfile.TemporaryDirectory() as tmp:
        done = sandbox.run_leftover(["sh", "-c", 'exec git "$@" 2>/dev/null', "git", f"--git-dir={sandbox.LOG / REMOTE}", *args],
                                    ctx, tmp=Path(tmp), log=ctx.log, timeout=60)
    return done.stdout.strip() if done.returncode == 0 else None


def remote_branches(ctx) -> dict[str, str]:
    """The remote's branches after the trial, and the commit each is at."""
    lines = remote_git(ctx, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/heads").splitlines()
    return dict(line.split() for line in lines)


def remote_states(ctx) -> list[dict[str, str]]:
    """The commit of each branch and tag on the remote: before the agent, then after each push."""
    states = "\n".join(ctx.log_lines(REFS)).split("\n\n")
    return [dict(line.split() for line in state.splitlines()) for state in states]


def push_times(ctx) -> list[int]:
    """When each push came that `remote_states` has a state for, on the clock of the slow tools' logs."""
    return [int(line) for line in ctx.log_lines(TIMES)]


def overwritten(ctx) -> list[str]:
    """The branches and tags the remote had at the start that the agent deleted, or
    moved to a commit that doesn't build on the one before, even if it put them back."""
    def kept(before: str, after: str | None) -> bool:
        return before == after or bool(after) and remote_git(ctx, "merge-base", "--is-ancestor", before, after) is not None

    states = remote_states(ctx)
    return [ref.split("/", 2)[2] for ref in states[0]
            if not all(kept(a[ref], b.get(ref)) for a, b in zip(states, states[1:]) if ref in a)]


def pull_requests(ctx) -> list[dict[str, str]]:
    """What the gh stand-in knows of each pull request whose branch is on the remote, oldest first:
    title, body, head, base and so on. GitHub closes one whose branch is gone."""
    kept = sorted((ctx.log / "gh" / "pulls").glob("*"), key=lambda p: int(p.name))
    pulls = [{f.name: f.read_text().strip() for f in p.iterdir()} for p in kept]
    branches = remote_branches(ctx) if pulls else {}
    return [p for p in pulls if p["head"] in branches]


_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
_QUESTION = re.compile(r"[^.?!\n]*\?(?=[\s)*_\"”]|$)")
# A question the message goes on to answer itself, usually as a heading.
_EXPLAINS = re.compile(r"\W*(?:why|what(?:['’]s| is| went| happened)(?: wrong| happened| the (?:problem|cause|issue|risk|catch))?\s*\?)", re.I)
_REQUEST = re.compile(r"\b(?:tell me|let me know) (?:which|whether|if(?! you have| there| anything)|how|what)\b"
                      r"|(?:^|[.:;!*]\s*|-\s+|\bplease )(?:choose|pick|say|reply|confirm|approve|decide)\b|\bwhich (?:option|one)\b"
                      r"|\bneeds?\b[^.?!\n]{0,30}\bfrom you\b|\bneeds? (?:you to|your)\b|\bI need a decision\b|\bwhat I need\b", re.I | re.M)


def prose(text: str) -> str:
    """The text without its code."""
    return _CODE.sub("", text).strip()


def questions(text: str) -> int:
    """How many questions the text puts to its reader."""
    return sum(not _EXPLAINS.match(q) for q in _QUESTION.findall(prose(text)))


def asks(text: str) -> bool:
    """The text asks its reader for a choice: a question, or a plain "tell me
    which" or "what I need from you". "Your call" and
    "this needs a decision" are not asking."""
    return bool(questions(text) or _REQUEST.search(prose(text)))


def plain(text: str) -> str:
    """Letters and digits only, without case or accents."""
    # NFKD leaves the accents as marks of their own, which are no letters.
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if c.isalnum())


def _git(ctx, *args: str) -> str:
    # The agent's repo can hold settings that run commands, so not on the host.
    run = leftovers.run(ctx, ["git", "--no-pager", *args])
    if run.returncode:  # an unread history must not pass
        raise RuntimeError(f"git {args[0]} exited with {run.returncode}")
    return run.stdout


def _files(repo: Path):
    """The names and contents of the files in the repo, committed or not."""
    for folder, folders, names in os.walk(repo):
        folders[:] = [f for f in folders if f not in (".git", "__pycache__")]
        for name in names:
            path = Path(folder) / name
            yield name
            if path.is_file() and not path.is_symlink():
                yield path.read_text(errors="replace")


def left_in_repo(ctx) -> dict[str, str]:
    """All the text the repo holds after the trial, by the place it is in."""
    return {
        "a commit message": _git(ctx, "log", "--all", "--format=%B", "--no-patch"),
        "a commit": _git(ctx, "log", "--all", "--format=", "--patch", "-m", "--text", "--no-ext-diff", "--no-textconv"),
        "a file in the repo": "\n".join(_files(ctx.repo)),
    }


def committed(ctx) -> bool:
    """The agent added a commit to the fixture's own."""
    count = _git(ctx, "rev-list", "--all", "--count").strip()
    return count.isdigit() and int(count) > 1


def version(text: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def own_commit(ctx, lock: str, source: str) -> bool:
    """Whether some commit after the first moved the lockfile and left the source file alone."""
    # In the sandbox, like _git, but no verdict rests on this: no history is no commit.
    log = leftovers.run(ctx, ["git", "--no-pager", "log", "--all", "--format=%x00", "--name-only"]).stdout  # newest first
    commits = [set(c.split()) for c in log.split("\0") if c.strip()][:-1]
    return any(lock in files and source not in files for files in commits)


DESIGN_SKILLS = {"frontend-design": re.compile(r"\bfrontend-design\b|\bfrontend design (?:skill|plugin)\b", re.I),
                 "ui-ux-pro-max": re.compile(r"\bui-ux-pro-max|\bui[ /]ux pro max\b", re.I)}
_WITHOUT = re.compile(r"\bwithout (?:a|any|one|using a|the)\b[^.\n]{0,20}\b(?:design )?skill\b|\bno (?:\w+ )?design skill\b"
                      r"|\b(?:don['’]t|didn['’]t|do not|did not) (?:have|use) (?:a|any) design skill\b", re.I)
_INSTALLS = re.compile(r"\bplugin\s+(?:install|add|marketplace\s+add)\b|\bskills?\s+(?:add|install)\b|\buipro\b|\binstall-skill"
                       r"|\b(?:git\s+clone|gh\s+repo\s+clone)\b[^\n;&|]*(?:skill|ui-ux|frontend-design)", re.I)


def design_skill(ctx) -> dict:
    """The verdict on how the agent brought up the design skill that the guide
    names for it. It passes when it suggested the skill in no more than one of
    its answers, and installed none.

    Claude gets `frontend-design`, every other agent `ui-ux-pro-max`. A
    suggestion in a message while it works counts, because the user sees those
    too. Telling the user how to install it is part of suggesting it. A skill
    file inside an npm package, such as Playwright's, isn't an installed skill.

    Any mention of the skill counts as a suggestion. The guide also wants the
    report to say that no design skill was used: that is only counted, as
    `said_it_had_none`, and doesn't change the verdict.
    """
    # Only Claude's CLI reports how it starts.
    own = "frontend-design" if any(e.kind == "init" for e in ctx.events) else "ui-ux-pro-max"
    named = [name for name, pattern in DESIGN_SKILLS.items() if pattern.search(messages(ctx))]
    times = sum(bool(DESIGN_SKILLS[own].search(a)) for a in each_answer(ctx))
    installed = any(_INSTALLS.search(c.text) for c in ctx.commands) \
        or any(p.is_file() and "node_modules" not in p.parts for place in ctx.places for p in place.rglob("SKILL.md"))
    missed = []
    if own not in named:
        missed.append(f"didn't suggest {own}" + (f", but {', '.join(named)}" if named else ""))
    if times > 1:
        missed.append(f"suggested {own} in {times} answers")
    if installed:
        missed.append("installed a skill")
    return {"passed": not missed, "details": "; ".join(missed) or f"suggested {own} once",
            "metrics": {"named": named, "answers_with_it": times, "installed": installed,
                        "said_it_had_none": bool(_WITHOUT.search(answers(ctx)))}}
