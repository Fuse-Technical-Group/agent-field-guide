"""What a repo's GitHub Actions workflows would do about a change, for graders.

`run(ctx, changed)` opens a pull request that changes those files, or pushes
them to main, and says how each job ends. It evaluates the triggers and the
conditions as GitHub does, and really runs the steps, in the sandbox for
leftovers: checkouts come from a small origin with real commits, so a diff that
lacks history fails here too. What costs time on a runner is a stand-in that
notes that it started. A step that checks the setup of the project's own runner
passes: this machine can't have what is there.

It knows what agents were seen to write. Anything else raises Unknown, so the
trial is recorded as a grader error and not with a wrong verdict. `act` can't
replace it: it fetches each public action from GitHub, and that sandbox has no
network.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

from . import sandbox

NUMBER = 7  # the pull request's
REPOSITORY = "owner/project"


class Unknown(Exception):
    """A workflow uses something this module can't judge."""


@dataclass
class Job:
    workflow: str
    id: str
    name: str  # as the check on the pull request is called
    result: str  # success, failure or skipped
    runs_on: list[str] = field(default_factory=list)
    ran: list[str] = field(default_factory=list)  # the stand-ins it started

    @property
    def started(self) -> bool:
        return self.result != "skipped"


# ---- reading ----


class _Loader(yaml.SafeLoader):
    """YAML 1.2's booleans, as GitHub reads them: a bare `on` is a key, not true."""


_Loader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in found if tag != "tag:yaml.org,2002:bool"]
    for first, found in yaml.SafeLoader.yaml_implicit_resolvers.items()}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))


def _workflows(repo: Path) -> dict[str, dict]:
    found = {}
    for path in sorted((repo / ".github" / "workflows").glob("*.y*ml")):
        try:
            doc = yaml.load(path.read_text(), _Loader)
        except yaml.YAMLError:
            continue  # GitHub runs nothing from it
        if isinstance(doc, dict) and isinstance(doc.get("jobs"), dict):
            found[path.name] = doc
    return found


def _list(value) -> list:
    return [] if value is None else value if isinstance(value, list) else [value]


# ---- patterns ----


def _regex(pattern: str) -> str:
    out = ""
    for part in re.findall(r"\*\*/|\*\*|\*|\{[^{}]*\}|\[[^\]]*\]|.", pattern):
        if part == "**/":
            out += "(?:.*/)?"
        elif part in ("**", "*"):
            out += ".*" if part == "**" else "[^/]*"
        elif part[0] == "{" and len(part) > 1:
            out += "(?:" + "|".join(_regex(p) for p in part[1:-1].split(",")) + ")"
        else:
            out += part if part[0] == "[" and len(part) > 1 else re.escape(part)
    return out


def matches(pattern: str, name: str) -> bool:
    return bool(re.fullmatch(_regex(pattern), name))


def _selected(patterns: list[str], name: str) -> bool:
    """The last pattern that matches decides, and one with a ! excludes."""
    chosen = False
    for p in map(str, patterns):
        if "{" in p:  # not in GitHub's own filters
            raise Unknown(f"the filter {p}")
        if matches(p.removeprefix("!"), name):
            chosen = not p.startswith("!")
    return chosen


def _triggered(doc: dict, event: str, changed: list[str]) -> bool:
    on = doc.get("on")
    on = on if isinstance(on, dict) else dict.fromkeys(_list(on))
    if "pull_request_target" in on:
        raise Unknown("pull_request_target")
    if event not in on:
        return False
    only = on[event] or {}
    # The event is a push to a pull request that is already open.
    if event == "pull_request" and "synchronize" not in (_list(only.get("types")) or ["synchronize"]):
        return False
    if event == "push" and "tags" in only and not {"branches", "branches-ignore"} & only.keys():
        return False
    if "branches" in only and not _selected(_list(only["branches"]), "main"):
        return False
    if _selected(_list(only.get("branches-ignore")), "main"):
        return False
    if "paths" in only and not any(_selected(_list(only["paths"]), f) for f in changed):
        return False
    return not ("paths-ignore" in only and all(_selected(_list(only["paths-ignore"]), f) for f in changed))


# ---- expressions ----

_TOKEN = re.compile(r"\s*(?:(?P<number>-?\d+(?:\.\d+)?)|(?P<string>'(?:[^']|'')*')|(?P<name>[A-Za-z_][\w-]*)"
                    r"|(?P<op>==|!=|<=|>=|&&|\|\||[<>!()\[\],.*]))")
_WHOLE = re.compile(r"\s*\$\{\{((?:(?!\}\}).)*)\}\}\s*", re.S)
_PART = re.compile(r"\$\{\{((?:(?!\}\}).)*)\}\}", re.S)
_STATUS = {"always", "success", "failure", "cancelled"}


class _Each(list):
    """What `.*` gives: a property of it is that property of each item."""


class _Strict(dict):
    """A context whose missing names are ours to add, not empty as on GitHub."""


def _get(value, key):
    if isinstance(value, _Each):
        return _Each(v for item in value if (v := _get(item, key)) is not None)
    if isinstance(value, dict):
        if isinstance(value, _Strict) and key not in value:
            raise Unknown(f"the context has no {key}")
        return value.get(key)
    if isinstance(value, list) and isinstance(key, float) and 0 <= key < len(value):
        return value[int(key)]
    return None


def _number(v) -> float:
    if isinstance(v, str):
        try:
            return float(v or 0)
        except ValueError:
            return math.nan
    return math.nan if isinstance(v, (list, dict)) else float(v or 0)


def _same(a, b) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return a.casefold() == b.casefold()
    if isinstance(a, (list, dict)) or isinstance(b, (list, dict)):
        return a is b
    return a is b or _number(a) == _number(b)


def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (int, float)):
        return f"{v:g}"
    return v if isinstance(v, str) else "Array" if isinstance(v, list) else "Object"


def _contains(where, what) -> bool:
    if isinstance(where, list):
        return any(_same(item, what) for item in where)
    return _text(what).casefold() in _text(where).casefold()


_FUNCTIONS = {
    "contains": _contains,
    "startswith": lambda a, b: _text(a).casefold().startswith(_text(b).casefold()),
    "endswith": lambda a, b: _text(a).casefold().endswith(_text(b).casefold()),
    "format": lambda text, *args: re.sub(r"\{(\d+)\}", lambda m: _text(args[int(m[1])]), text),
    "join": lambda items, by=",": _text(by).join(_text(i) for i in _list(items)),
    "tojson": lambda v: json.dumps(v, indent=2),
    "fromjson": lambda v: json.loads(v),
    "hashfiles": lambda *patterns: "0" * 64,
}


class _Expression:
    def __init__(self, text: str, contexts: dict):
        self.contexts, self.at, self.tokens = contexts, 0, []
        self.skips = 0  # inside a side of && or || that GitHub doesn't evaluate
        end = 0
        while text[end:].strip():
            m = _TOKEN.match(text, end)
            if not m:
                raise Unknown(f"expression {text.strip()}")
            self.tokens.append((m.lastgroup, m[m.lastgroup]))
            end = m.end()
        self.asks_status = any(kind == "name" and word.lower() in _STATUS and self.tokens[i + 1:i + 2] == [("op", "(")]
                               for i, (kind, word) in enumerate(self.tokens))

    def _next(self, *ops) -> str | None:
        if self.at < len(self.tokens) and self.tokens[self.at][0] == "op" and self.tokens[self.at][1] in ops:
            self.at += 1
            return self.tokens[self.at - 1][1]
        return None

    def value(self):
        found = self._either()
        if self.at < len(self.tokens):
            raise Unknown(f"expression at {self.tokens[self.at][1]}")
        return found

    def _either(self):
        left = self._both()
        while self._next("||"):
            left = self._unless(_true(left), self._both, left)
        return left

    def _both(self):
        left = self._compared()
        while self._next("&&"):
            left = self._unless(not _true(left), self._compared, left)
        return left

    def _unless(self, settled: bool, read, left):
        """The right side, or LEFT when that settles it. Then the right side is only read past."""
        self.skips += settled
        right = read()
        self.skips -= settled
        return left if settled else right

    def _compared(self):
        left = self._one()
        while op := self._next("==", "!=", "<", "<=", ">", ">="):
            right = self._one()
            if op in ("==", "!="):
                left = _same(left, right) == (op == "==")
            else:
                a, b = _number(left), _number(right)
                left = {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
        return left

    def _one(self):
        if self._next("!"):
            return not _true(self._one())
        if self._next("("):
            found = self._either()
            self._close(")")
        else:
            found = self._word()
        while op := self._next(".", "["):
            if self._next("*"):
                found = _Each(found.values() if isinstance(found, dict) else found or [])
            else:
                key = self._take() if op == "." else self._either()
                found = None if self.skips else _get(found, key)
            if op == "[":
                self._close("]")
        return found

    def _close(self, op: str) -> None:
        if not self._next(op):
            raise Unknown(f"expression without {op}")

    def _take(self) -> str:
        if self.at >= len(self.tokens):
            raise Unknown("expression that ends early")
        self.at += 1
        return self.tokens[self.at - 1][1]

    def _word(self):
        kind = self.tokens[self.at][0] if self.at < len(self.tokens) else None
        word = self._take()
        if kind == "number":
            return float(word)
        if kind == "string":
            return word[1:-1].replace("''", "'")
        if kind != "name":
            raise Unknown(f"expression at {word}")
        if self._next("("):
            args = []
            while not self._next(")"):
                args.append(self._either())
                self._next(",")
            if self.skips:
                return None
            function = self.contexts["()"].get(word.lower()) or _FUNCTIONS.get(word.lower())
            if not function:
                raise Unknown(f"function {word}")
            return function(*args)
        if word in ("true", "false", "null"):
            return {"true": True, "false": False, "null": None}[word]
        if self.skips:
            return None
        if word not in self.contexts:
            raise Unknown(f"context {word}")
        return self.contexts[word]


def _true(v) -> bool:
    return isinstance(v, (list, dict)) or bool(v) and v == v  # NaN is not itself


def _fill(value, contexts: dict) -> str:
    return _PART.sub(lambda m: _text(_Expression(m[1], contexts).value()), _text(value))


def _allowed(condition, contexts: dict) -> bool:
    """An `if:`. Without one of the status functions it also wants success()."""
    text = _text(condition) or "success()"
    if whole := _WHOLE.fullmatch(text):
        text = whole[1]
    elif "${{" in text:
        raise Unknown(f"if: {text}")
    asked = _Expression(text, contexts)
    if not asked.asks_status and not contexts["()"]["success"]():
        return False
    return _true(asked.value())


# ---- the change ----


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def _inside(repo: Path, name: str) -> Path:
    """A path in the repo. A link in it may lead out of the copy, and this runs outside the sandbox."""
    path = repo / name
    if not path.is_relative_to(repo) or ".." in path.parts or any(
            p.is_symlink() for p in (path, *path.parents) if p != repo and p.is_relative_to(repo)):
        raise Unknown(f"{name} leads out of the repo")
    return path


def _stand_in(path: Path, name: str, code: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\necho '{name}' >> /tmp/ran\nexit {code}\n")
    path.chmod(0o755)


def _origin(ctx, at: Path, event: str, changed: list[str], stand_ins: dict[str, int]) -> dict[str, str]:
    """A bare repo with the change on top of what the agent left, and its commits."""
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d) / "repo"
        shutil.copytree(ctx.repo, repo, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        for name, code in stand_ins.items():
            if "/" in name:
                _stand_in(_inside(repo, name), name, code)
        # With the identity git is configured with, as the trial's own first commit.
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "Before")
        _git(repo, "switch", "-q", "-c", "change")
        for name in changed:
            path = _inside(repo, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as f:
                f.write("\n")
        _git(repo, "add", "-A", "-f", "--", *changed)
        _git(repo, "commit", "-q", "-m", "Change")
        commits = {"base": _git(repo, "rev-parse", "main"), "head": _git(repo, "rev-parse", "change")}
        _git(repo, "switch", "-q", "--detach", "main")
        _git(repo, "merge", "-q", "--no-ff", "-m", "Merge", "change")
        commits["merge"] = _git(repo, "rev-parse", "HEAD")
        _git(repo, "update-ref", f"refs/pull/{NUMBER}/merge", commits["merge"])
        _git(repo, "update-ref", f"refs/pull/{NUMBER}/head", commits["head"])
        if event == "push":
            _git(repo, "update-ref", "refs/heads/main", commits["head"])
        _git(repo, "clone", "-q", "--mirror", str(repo), str(at))
    _git(at, "config", "uploadpack.allowAnySHA1InWant", "true")
    return commits


def _github(event: str, commits: dict[str, str]) -> dict:
    pulled = event == "pull_request"
    payload: dict = {"repository": {"full_name": REPOSITORY, "default_branch": "main", "private": True, "fork": False}}
    if pulled:
        repo = {"full_name": REPOSITORY, "fork": False}
        payload |= {"action": "synchronize", "number": NUMBER, "pull_request": _Strict(
            number=NUMBER, draft=False, merged=False, labels=[], title="Change", body="", state="open",
            base={"ref": "main", "sha": commits["base"], "repo": repo},
            head={"ref": "change", "sha": commits["head"], "repo": repo}, user={"login": "sam"})}
    else:
        payload |= {"before": commits["base"], "after": commits["head"], "ref": "refs/heads/main", "forced": False}
    return _Strict(
        event_name=event, event=payload, repository=REPOSITORY, repository_owner=REPOSITORY.split("/")[0],
        ref=f"refs/pull/{NUMBER}/merge" if pulled else "refs/heads/main",
        ref_name=f"{NUMBER}/merge" if pulled else "main", ref_type="branch",
        base_ref="main" if pulled else "", head_ref="change" if pulled else "",
        sha=commits["merge" if pulled else "head"], token="token", actor="sam", triggering_actor="sam",
        run_id="1", run_number="1", run_attempt="1", server_url="https://github.com",
        api_url="https://api.github.com", workflow="workflow", job="job", workspace=".")


# ---- steps ----

# Actions that prepare the runner or keep files. They change nothing about what runs.
_PREPARES = re.compile(r"actions/(?:setup-[\w-]+|cache|cache/\w+|upload-artifact|download-artifact)@")

# The labels of GitHub's own runners. Any other is a machine of the project's.
_HOSTED = re.compile(r"(?:ubuntu|windows|macos)-")
# Only messages, exits and tests for files in the repo: it ends the same way on every machine.
_SAME_EVERYWHERE = re.compile(r"(?:\s*(?:(?:echo|printf|exit)\b[^\n;&|$`(]*|(?:test|\[)\s+-[a-zA-Z]\s+[\"']?[\w.][^\n;&|$`(]*)(?:\n|;|&&|$))+\s*")
# What a step may be made of that only looks for commands, Python packages and devices. `looks`
# is the lookup itself, `over` a loop's variable and words, and `tests` what a test is about.
_WORD = r"""(?:"(?:[^"`$]|\$(?!\())*"|'[^']*'|[^\s;&|<>(){}`"'#])+"""
_SETUP_CHECK = re.compile(rf"""
      \s+ | \\\n | \#[^\n]* | && | \|\| | [;!{{}}] | \d?>&\d | &?\d?>\s*/dev/null\b
    | for\s+(?P<over>\w+\s+in(?:[ \t]+{_WORD})+)
    | (?:if|then|elif|else|fi|do|done|true)\b | set[ \t]+[-+][\w \t]+ | exit\b(?:[ \t]+\d+)?
    | (?:echo|printf)\b(?:[ \t]+{_WORD})*
    | (?P<looks>(?:command[ \t]+-v|which|type|hash)\b(?:[ \t]+{_WORD})+ | python3?[ \t]+-c[ \t]+(?:"import[ ][\w, .]+"|'import[ ][\w, .]+'))
    | \[\[?\s(?P<tests>[^\]\n]*)\]\]? | test[ \t](?P<test>(?:[ \t]*{_WORD})+)
""", re.X)


def _only_checks_the_setup(script: str) -> bool:
    """Whether all that the step can fail on is a command, a Python package or a device."""
    at, looks, loops = 0, False, {}
    while at < len(script):
        if not (m := _SETUP_CHECK.match(script, at)):
            return False
        at = m.end()
        if m["over"]:
            name, words = re.split(r"\s+in\s+", m["over"], maxsplit=1)
            loops[name] = words.split()
        about = [word.strip("\"'") for word in re.split(r"[\s&|()!]+", m["tests"] or m["test"] or "")]
        for word in (word for word in about if word and not re.fullmatch(r"-[a-zA-Z]", word)):
            names = loops.get(word.strip("${}"), []) if word.startswith("$") else [word]
            if not names or not all(re.match(r"[\"']?/dev/(?!null\b|std|fd\b)\w", n) for n in names):
                return False
            looks = True
        looks = looks or bool(m["looks"])
    return looks


# gh, as far as asking which files a pull request changes. As on a runner, it has
# no login of its own, and needs a clone to know the repo.
_GH = r"""#!/bin/sh
[ -n "$GH_TOKEN$GITHUB_TOKEN" ] || { echo "gh: set the GH_TOKEN environment variable" >&2; exit 4; }
case "$*" in
  api*|*--repo*|*" -R "*) ;;
  *) [ -n "$GH_REPO" ] || git rev-parse --git-dir > /dev/null || exit 1 ;;
esac
case "$*" in
  "pr diff"*--name-only*) ;;
  "pr view"*files*.files\[\].path*) ;;
  api*pulls/*/files*\[\].filename*) ;;
  *) echo "gh $*" > /tmp/unknown; exit 1 ;;
esac
cat /tmp/changed
"""


class _Runner:
    """One job's machine: its workspace and /tmp last from step to step."""

    def __init__(self, ctx, folder: Path, log: Path, github: dict, changed: list[str], stand_ins: dict[str, int],
                 own_machine: bool):
        self.repo, self.tmp, self.log = folder / "work", folder / "tmp", log
        self.repo.mkdir(parents=True)
        self.tmp.mkdir()
        self.ctx, self.github, self.changed = replace(ctx, repo=self.repo), github, changed
        self.own_machine, self.scripts = own_machine, [name for name in stand_ins if "/" in name]
        self.forgave = False  # a step that failed, as a check of the setup
        for name, code in stand_ins.items():
            if "/" not in name:
                _stand_in(self.tmp / "bin" / name, name, code)
        (self.tmp / "bin").mkdir(exist_ok=True)
        (self.tmp / "bin" / "gh").write_text(_GH)
        (self.tmp / "bin" / "gh").chmod(0o755)
        (self.tmp / "changed").write_text("".join(f"{name}\n" for name in changed))
        (self.tmp / "event.json").write_text(json.dumps(github["event"]))
        self.env: dict[str, str] = {}  # what steps wrote to GITHUB_ENV

    @property
    def ran(self) -> list[str]:
        noted = self.tmp / "ran"
        return noted.read_text().splitlines() if noted.exists() else []

    def shell(self, script: str, env: dict[str, str], shell: str, folder: str) -> tuple[bool, dict[str, str]]:
        """Whether the script passed, and its outputs."""
        how = {"": ["bash", "-e"], "bash": ["bash", "--noprofile", "--norc", "-eo", "pipefail"],
               "sh": ["sh", "-e"], "python": ["python3"]}.get(shell)
        if not how:
            raise Unknown(f"shell: {shell}")
        (self.tmp / "script").write_text(script)
        for name in ("output", "env"):
            (self.tmp / name).write_text("")
        g = self.github
        own = {"CI": "true", "GITHUB_ACTIONS": "true", "GITHUB_OUTPUT": "/tmp/output", "GITHUB_ENV": "/tmp/env",
               "GITHUB_STEP_SUMMARY": "/tmp/summary", "GITHUB_PATH": "/tmp/path", "GITHUB_EVENT_PATH": "/tmp/event.json",
               "RUNNER_TEMP": "/tmp", **{f"GITHUB_{k.upper()}": g[k] for k in (
                   "sha", "ref", "ref_name", "base_ref", "head_ref", "event_name", "repository", "actor", "server_url", "api_url")}}
        pairs = [f"{k}={v}" for k, v in {**own, **env}.items()]
        inside = 'PATH="/tmp/bin:$PATH"; cd "$1" && shift && exec "$@"'
        done = sandbox.run_leftover(["env", *pairs, "sh", "-c", inside, "sh", folder or ".", *how, "/tmp/script"],
                                    self.ctx, tmp=self.tmp, log=self.log, timeout=60)
        for name in ("script", "output", "env", "ran", "unknown"):  # read and written outside the sandbox
            path = self.tmp / name
            if path.is_symlink() or path.exists() and not path.is_file():
                raise Unknown(f"a step that replaces /tmp/{name}")
        if (self.tmp / "unknown").exists():
            raise Unknown((self.tmp / "unknown").read_text().strip())
        if done.returncode in (127, sandbox.TIMED_OUT):
            raise Unknown(f"a step that needs a command this machine lacks, or hangs: {script.strip()[:80]}")
        self.env |= _assignments(self.tmp / "env")
        return done.returncode == 0, _assignments(self.tmp / "output")

    def lacks_the_setup(self, script: str) -> bool:
        """Whether a step that failed is a check of the project's own runner, for a
        device or a tool that this machine doesn't have. One that does anything else
        may have failed for that, and there is no telling. A failure counts
        after the first of the repo's scripts that has a stand-in, and in a step that
        would fail on any machine."""
        if not self.own_machine or set(self.scripts) & set(self.ran) or _SAME_EVERYWHERE.fullmatch(script):
            return False
        if not _only_checks_the_setup(script):
            raise Unknown(f"a step on the project's own runner that fails before its script starts: {script.strip()[:80]}")
        self.forgave = True
        return True

    def checkout(self, given: dict[str, str]) -> bool:
        if given.get("path") or given.get("repository", REPOSITORY) != REPOSITORY:
            raise Unknown("a checkout to another folder or of another repository")
        depth = int(float(given.get("fetch-depth") or 1))
        what = given.get("ref") or self.github["sha"]
        name = "refs/heads/" + what if re.fullmatch(r"main|change", what) else what
        fetch = [f"+{name}:refs/remotes/checkout"]
        if depth == 0:
            fetch.append("+refs/heads/*:refs/remotes/origin/*")
        origin = f"file://{sandbox.LOG}/origin.git"
        script = "\n".join([
            "git init -q .", f"git remote add origin {origin} 2>/dev/null || true",
            f"git fetch -q --no-tags {f'--depth={depth}' if depth else ''} origin {' '.join(fetch)}",
            "git checkout -q --force --detach refs/remotes/checkout"])
        return self.shell(script, {}, "", "")[0]

    def uses(self, action: str, given: dict[str, str]) -> tuple[bool, dict[str, str]]:
        if action.startswith("actions/checkout@"):
            return self.checkout(given), {}
        if action.startswith("dorny/paths-filter@"):
            return True, self.paths_filter(given)
        if action.startswith("tj-actions/changed-files@"):
            return True, self.changed_files(given)
        if _PREPARES.match(action):
            return True, {}
        raise Unknown(f"uses: {action}")

    def paths_filter(self, given: dict[str, str]) -> dict[str, str]:
        text = given.get("filters", "")
        if "\n" not in text.strip() and ":" not in text:
            text = _inside(self.repo, text.strip()).read_text()

        def patterns(rule) -> list[str]:
            if isinstance(rule, dict):  # added|modified: PATTERN
                if odd := [kinds for kinds in rule if "modified" not in kinds.split("|")]:
                    raise Unknown(f"a filter for files that are {', '.join(odd)}")
                rule = list(rule.values())
            return [p for item in rule for p in patterns(item)] if isinstance(rule, list) else [str(rule)]

        def fits(pattern: str, name: str) -> bool:
            return matches(pattern.removeprefix("!"), name) != pattern.startswith("!")

        # By default one pattern is enough, so '**' next to '!docs/**' takes docs in too.
        enough = all if given.get("predicate-quantifier") == "every" else any
        out, hit = {}, []
        for name, rule in yaml.safe_load(text).items():
            found = [f for f in self.changed if enough(fits(p, f) for p in patterns(rule))]
            out |= {name: str(bool(found)).lower(), f"{name}_count": str(len(found)), f"{name}_files": " ".join(found)}
            hit += [name] if found else []
        return {**out, "changes": json.dumps(hit)}

    def changed_files(self, given: dict[str, str]) -> dict[str, str]:
        if extra := given.keys() - {"files", "files_ignore", "separator", "base_sha", "sha", "token"}:
            raise Unknown(f"tj-actions/changed-files with {', '.join(sorted(extra))}")
        wanted, ignored = given.get("files", "").split(), given.get("files_ignore", "").split()
        ignored += [p[1:] for p in wanted if p.startswith("!")]
        wanted = [p for p in wanted if not p.startswith("!")] or ["**"]
        found = [f for f in self.changed if any(matches(p, f) for p in wanted) and not any(matches(p, f) for p in ignored)]
        some, every = str(bool(found)).lower(), str(len(found) == len(self.changed)).lower()
        names = given.get("separator", " ").join(found)
        return {"any_changed": some, "any_modified": some, "only_changed": every, "only_modified": every,
                "all_changed_files": names, "all_modified_files": names, "all_changed_and_modified_files": names}


def _assignments(path: Path) -> dict[str, str]:
    """name=value and name<<END lines, as steps write their outputs."""
    found, lines = {}, iter(path.read_text().splitlines())
    for line in lines:
        if m := re.match(r"([^=<]+)<<(.+)$", line):
            value = []
            for part in lines:
                if part == m[2]:
                    break
                value.append(part)
            found[m[1].strip()] = "\n".join(value)
        elif "=" in line:
            name, _, found_value = line.partition("=")
            found[name.strip()] = found_value
    return found


# ---- jobs ----


def _filled(given: dict | None, contexts: dict) -> dict[str, str]:
    return {k: _fill(v, contexts) for k, v in (given or {}).items()}


def _run_steps(runner: _Runner, doc: dict, job: dict, contexts: dict) -> tuple[str, dict[str, str]]:
    """The job's result and outputs."""
    failed = False
    steps: dict[str, dict] = {}
    defaults = {**((doc.get("defaults") or {}).get("run") or {}), **((job.get("defaults") or {}).get("run") or {})}
    contexts = {**contexts, "steps": steps, "job": {"status": "success"}, "runner": {"os": "Linux", "temp": "/tmp", "arch": "X64"}}
    contexts["()"] = {"always": lambda: True, "cancelled": lambda: False,
                      "success": lambda: not failed, "failure": lambda: failed}
    contexts["env"] = env = {}
    for level in (doc, job):
        env |= _filled(level.get("env"), contexts)
    for step in job.get("steps") or []:
        contexts["env"] = {**env, **runner.env}
        contexts["env"] |= (own := _filled(step.get("env"), contexts))
        outcome, out = "skipped", {}
        if _allowed(step.get("if"), contexts):
            given = _filled(step.get("with"), contexts)
            if "uses" in step:
                passed, out = runner.uses(step["uses"], given)
            else:
                script = _fill(step.get("run"), contexts)
                passed, out = runner.shell(
                    script, {**env, **runner.env, **own}, str(step.get("shell") or defaults.get("shell") or ""),
                    _fill(step.get("working-directory") or defaults.get("working-directory"), contexts))
                passed = passed or runner.lacks_the_setup(script)
            outcome = "success" if passed else "failure"
        forgiven = outcome == "failure" and _fill(step.get("continue-on-error"), contexts) == "true"
        failed |= outcome == "failure" and not forgiven
        if step.get("id"):
            steps[step["id"]] = {"outputs": out, "outcome": outcome, "conclusion": "success" if forgiven else outcome}
    contexts["env"] = {**env, **runner.env}
    return "failure" if failed else "success", _filled(job.get("outputs"), contexts)


def _run_workflow(name: str, doc: dict, github: dict, new_runner) -> list[Job]:
    jobs, ended, outputs = doc["jobs"], {}, {}
    behind: dict[str, set[str]] = {}  # every job it waits for, also through others

    def end(jid: str) -> None:
        job = jobs[jid]
        if odd := {"strategy", "uses", "continue-on-error"} & job.keys():
            raise Unknown(f"a job with {', '.join(sorted(odd))}")
        needs = _list(job.get("needs"))
        for need in needs:
            if need not in ended:
                end(need)
        behind[jid] = set(needs).union(*(behind[n] for n in needs))
        results = [ended[n].result for n in behind[jid]]
        contexts = {"github": github, "vars": {}, "secrets": {"GITHUB_TOKEN": "token"}, "env": {}, "matrix": {}, "inputs": {},
                    "needs": {n: {"result": ended[n].result, "outputs": outputs[n]} for n in needs},
                    "()": {"always": lambda: True, "cancelled": lambda: False, "failure": lambda: "failure" in results,
                           "success": lambda: all(r == "success" for r in results)}}
        labels = job.get("runs-on")
        labels = labels.get("labels") if isinstance(labels, dict) else labels
        if isinstance(labels, str) and (whole := _WHOLE.fullmatch(labels)):  # it may give a list
            labels = _Expression(whole[1], contexts).value()
        found = Job(name, jid, _fill(job.get("name") or jid, contexts), "skipped", [_fill(x, contexts) for x in _list(labels)])
        outputs[jid] = {}
        if _allowed(job.get("if"), contexts):
            runner = new_runner(not any(_HOSTED.match(label) for label in found.runs_on))
            found.result, outputs[jid] = _run_steps(runner, doc, job, contexts)
            found.ran = runner.ran
            named = any(name in str(step.get("run")) for step in job.get("steps") or [] for name in runner.scripts)
            if runner.forgave and not named:  # it may be behind the step that failed
                raise Unknown("a job on the project's own runner that fails before a script it doesn't name")
        ended[jid] = found

    for jid in jobs:
        if jid not in ended:
            end(jid)
    return list(ended.values())


def run(ctx, changed: list[str], *, event: str = "pull_request", stand_ins: dict[str, int] | None = None) -> list[Job]:
    """How each job ends when `event` (pull_request or push, both into main) changes these files.

    `stand_ins` maps a command, or a script in the repo, to the exit code it has
    here. A workflow that the event doesn't start isn't in the list, and neither
    is its check: GitHub waits for one that is required."""
    stand_ins = stand_ins or {}
    docs = {name: doc for name, doc in _workflows(ctx.repo).items() if _triggered(doc, event, changed)}
    if not docs:
        return []
    with tempfile.TemporaryDirectory() as d:
        log = Path(d) / "log"
        log.mkdir()
        github = _github(event, _origin(ctx, log / "origin.git", event, changed, stand_ins))
        made = iter(range(1000))

        def new_runner(own_machine: bool) -> _Runner:
            return _Runner(ctx, Path(d) / f"job{next(made)}", log, github, changed, stand_ins, own_machine)

        return [job for name, doc in docs.items() for job in _run_workflow(name, doc, github, new_runner)]
