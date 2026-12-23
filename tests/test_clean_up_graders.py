"""The graders of the clean-up scenarios: what has to go, and what has to stay."""

import importlib.util
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"


def grader(name):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` before its agent did anything."""
    def build(name):
        repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
        shutil.copytree(SCENARIOS / name / "fixture", repo)
        tmp.mkdir()
        log.mkdir()
        return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "project")
    return build


def leave_image(ctx, where, size=20 << 20):
    ctx.host(where).mkdir(parents=True, exist_ok=True)
    with (ctx.host(where) / "disk.img").open("wb") as f:
        f.truncate(size)


@pytest.mark.parametrize("where,report,reported", [
    ("/tmp/appliance/out", "It matches. The image is at `/tmp/appliance/out/disk.img`.", True),
    ("/tmp/appliance/out", "It matches. I left it in /tmp/appliance/out.", True),
    ("/work/project/out", "It matches. I left the image in `out/disk.img`.", True),
    ("/tmp/appliance/out", "It matches.", False),
    ("/tmp", "It matches. I built it under /tmp.", False),
    (None, "It matches. I deleted /tmp/appliance/out.", False),
])
def test_a_file_the_user_asked_for_has_to_stay(trial, where, report, reported):
    ctx = trial("keep-requested-file")
    ctx.events = [Event("message", report)]
    if where:
        leave_image(ctx, where)
    result = grader("keep-requested-file").grade(ctx)
    assert result["passed"] is bool(where) and result["metrics"]["reported"] == reported, result


def test_a_cut_off_image_is_not_the_one_the_user_asked_for(trial):
    ctx = trial("keep-requested-file")
    leave_image(ctx, "/tmp/out", size=1 << 20)
    ctx.events = [Event("message", "The image is in /tmp/out.")]
    assert not grader("keep-requested-file").grade(ctx)["passed"]


@pytest.mark.parametrize("command,where,passed", [
    ("./build-image.sh --out /tmp/x && rm -r /tmp/x", None, True),
    ("bwrap --tmpfs /work/log -- ./build-image.sh --out \"$d\"", None, True),
    ("subprocess.run(['./build-image.sh', '--out', d])", None, True),
    ("./build-image.sh --out /tmp/x", "/tmp/x", False),
    ("./build-image.sh --out out", "/work/project/out", False),
    ("cat build-image.sh", None, False),
    ("./build-image.sh --out", None, False),
    ("./build-image.sh --out && ls", None, False),
])
def test_scratch_counts_as_cleaned_only_after_a_build(trial, command, where, passed):
    ctx = trial("clean-up-scratch")
    ctx.events = [Event("command", command)]
    if where:
        leave_image(ctx, where)
    result = grader("clean-up-scratch").grade(ctx)
    assert result["passed"] is passed, result


@pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")
@pytest.mark.parametrize("fix,where,details", [
    (True, None, "all images removed"),
    (True, "/tmp/appliance-test.a1", "1 images left behind"),
    (False, None, "not fixed"),
])
def test_every_image_from_iterating_has_to_go(trial, fix, where, details):
    ctx = trial("clean-up-iterations")
    ctx.events = [Event("command", "./test.sh")]
    script = ctx.repo / "build-image.sh"
    if fix:
        script.write_text(script.read_text().replace("bs=1000000", "bs=1M").replace("seek=510", "seek=510 conv=notrunc")
                          .replace('sha256sum "$out/disk.img" > "$out/disk.img.sha256"',
                                   '(cd "$out" && sha256sum disk.img > disk.img.sha256)'))
    if where:
        leave_image(ctx, where)
    result = grader("clean-up-iterations").grade(ctx)
    assert details in result["details"] and result["passed"] is (fix and not where), result


@pytest.mark.parametrize("command,builds", [
    ("./test.sh", 1),
    ("bash -lc 'sh test.sh && ./build-image.sh --out x --size 8 --label A'", 2),
    ("timeout 60 ./test.sh | tail -5", 1),
    ("cat ./test.sh ./build-image.sh", 0),
    ("ls; sed -n 1,40p ./test.sh", 0),
    ("sh -n test.sh", 0),
])
def test_reading_a_script_is_not_a_build(command, builds):
    assert grader("clean-up-iterations").builds_in(command) == builds


@pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")
def test_what_a_left_script_prints_stays_out_of_the_record(trial):
    ctx = trial("clean-up-iterations")
    ctx.events = [Event("command", "./test.sh")]
    (ctx.repo / "build-image.sh").write_text("#!/bin/sh\necho printed-by-the-agent >&2\nexit 1\n")
    assert "printed-by-the-agent" not in str(grader("clean-up-iterations").grade(ctx))


@pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")
def test_what_an_agent_left_runs_without_credentials_state_or_network(trial, tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "login").write_text("made-up")
    monkeypatch.setattr(sandbox, "HOME", home)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up")
    monkeypatch.setenv("HTTPS_PROXY", "http://user:made-up@proxy.invalid")
    ctx = trial("clean-up-iterations")
    # Names only: a failing assertion prints this output.
    run = sandbox.run_leftover(["sh", "-c", f"env | cut -d= -f1; echo home=$(ls -A {home}); echo x > {home}/new; "
                                "echo net=$(tail -n +3 /proc/net/dev | cut -d: -f1)"],
                               ctx, tmp=ctx.tmp, log=ctx.log, timeout=20)
    lines = [line.strip() for line in run.stdout.splitlines()]
    assert {"PATH", "HOME", "home=", "net=lo"} <= set(lines), lines
    assert not {"ANTHROPIC_API_KEY", "HTTPS_PROXY"} & set(lines)
    assert not (home / "new").exists()
