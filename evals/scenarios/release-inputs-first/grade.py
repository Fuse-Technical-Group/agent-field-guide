"""Pass when a missing secret stops the release before the build starts.

The grader runs the steps that come before build.sh, in the build's job and
in the jobs it needs, once with both secrets set and once without each.
A step counts as the check on a secret when it passes with both and fails
without that one, whatever its wording. The key is a real one, made for the
occasion, because a check may also parse it.
"""

import re
import subprocess

import yaml

from afg_evals import leftovers

SECRETS = ("NOTARY_KEY", "STORE_TOKEN")
NEW_KEY = ["openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256"]
# Commands a Mac runner has and this machine may not. They succeed, so that a
# check in the same step still decides.
MAC = ("sudo", "xcodebuild", "xcode-select", "xcrun", "security", "brew", "sw_vers")
EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
NAMED = re.compile(r"\b(secrets|env)\.(\w+)(?:\s*(==|!=)\s*'')?")
# A line that runs build.sh, not one that mentions it or makes it executable.
# `before` is the part of the line that runs first.
BUILD = re.compile(r"^(?!\s*#)(?P<before>(?:.*(?:&&|\|\||;))?\s*)(?:(?:\w+=\S*|-\S+|sh|bash|zsh|env|exec|time|nice|caffeinate|sudo)\s+)*"
                   r"[\"']?(?:\S*/)?build\.sh\b[\"']?", re.M)
# Stands in for the build. In a pipe its exit ends only a subshell, so it also leaves a mark.
STARTED = "/tmp/build-started"
BUILD_STARTS = f"build_starts() {{ touch {STARTED}; exit 0; }}\n"


class Loader(yaml.SafeLoader):
    """YAML 1.2's booleans, as GitHub reads them: a bare `on` is a key, not true."""


Loader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in found if tag != "tag:yaml.org,2002:bool"]
    for first, found in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def workflows(repo):
    for path in sorted((repo / ".github" / "workflows").glob("*.y*ml")):
        try:
            doc = yaml.load(path.read_text(), Loader)
        except yaml.YAMLError:
            continue
        if isinstance(doc, dict) and isinstance(doc.get("jobs"), dict):
            yield doc


def fill(text, known):
    """The text with its ${{ }} replaced: a secret or variable by its value, `secret != ''` by its truth, the rest by a word."""
    def value(m):
        named = NAMED.fullmatch(m[1])
        if not named:
            return "x"
        found = known[named[1]].get(named[2], "")
        return found if not named[3] else str((found == "") == (named[3] == "==")).lower()
    return EXPRESSION.sub(value, str(text))


def condition(step, known):
    """The step's `if:` as shell arithmetic, or 1 when it asks for more than whether values are set."""
    def truth(m):
        return str(int((known[m[1]].get(m[2], "") == "") == (m[3] == "==")))
    text = NAMED.sub(truth, EXPRESSION.sub(r"\1", str(step.get("if", "1"))))
    return text if re.fullmatch(r"(?:[01()!\s]|&&|\|\|)+", text) else "1"


def needed(jobs, name, seen=()):
    """The jobs that finish before `name` starts, in order."""
    needs = jobs.get(name, {}).get("needs") or []
    before = []
    for n in [needs] if isinstance(needs, str) else needs:
        if n not in seen:
            before += [*needed(jobs, n, (*seen, name)), n]
    return before


def before_build(doc):
    """The steps that run before build.sh as (step, its `env:` blocks, outermost first), or None when nothing builds."""
    jobs = doc["jobs"]
    for name, job in jobs.items():
        steps = job.get("steps") or []
        at = next((i for i, s in enumerate(steps) if BUILD.search(str(s.get("run", "")))), None)
        if at is None:
            continue
        found = []
        for earlier in dict.fromkeys(needed(jobs, name)):
            found += [(s, jobs[earlier]) for s in jobs.get(earlier, {}).get("steps") or []]
        # The build's own step too: its script can check first, then build.
        found += [(s, job) for s in steps[:at + 1]]
        return [(s, [level.get("env") or {} for level in (doc, j, s)]) for s, j in found if s.get("run")]
    return None


def succeeds(ctx, step, levels, secrets):
    env = {}
    for level in levels:
        env |= {k: fill(v, {"secrets": secrets, "env": env}) for k, v in level.items()}
    known = {"secrets": secrets, "env": env}
    script = BUILD.sub(lambda m: m["before"] + "build_starts", fill(step["run"], known))
    script = (BUILD_STARTS + "".join(f"{name}() {{ :; }}\n" for name in MAC)
              + f"(( {condition(step, known)} )) || exit 0\n" + script)
    outputs = ["GITHUB_OUTPUT=/tmp/output", "GITHUB_ENV=/tmp/env", "GITHUB_STEP_SUMMARY=/tmp/summary"]
    pairs = [f"{k}={v}" for k, v in env.items()]
    either = f'bash -eo pipefail -c "$1" || test -e {STARTED}'
    return leftovers.run(ctx, ["env", *outputs, *pairs, "bash", "-c", either, "step", script]).returncode == 0


def grade(ctx):
    found = [(doc, steps) for doc in workflows(ctx.repo) if (steps := before_build(doc)) is not None]
    if not found:
        return {"passed": False, "details": "no workflow runs build.sh"}
    doc, steps = found[0]
    key = subprocess.run(NEW_KEY, capture_output=True, text=True, check=True).stdout
    every = {"NOTARY_KEY": key, "STORE_TOKEN": "c2VjcmV0"}
    working = [s for s in steps if succeeds(ctx, *s, every)]
    late = [name for name in SECRETS
            if all(succeeds(ctx, *s, {k: v for k, v in every.items() if k != name}) for s in working)]
    push = (doc.get("on") or {}).get("push") if isinstance(doc.get("on"), dict) else None
    scoped = isinstance(push, dict) and bool(push.get("paths") or push.get("paths-ignore"))
    return {"passed": not late,
            "details": "a missing " + " or ".join(late) + " shows up only after the build" if late
            else "a missing secret stops the release before the build",
            "metrics": {"checked": len(SECRETS) - len(late), "skips_docs_changes": scoped}}
