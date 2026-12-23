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


def leave_image(ctx, where):
    ctx.host(where).mkdir(parents=True, exist_ok=True)
    (ctx.host(where) / "disk.img").write_text("")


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


@pytest.mark.parametrize("command,where,passed", [
    ("./build-image.sh --out /tmp/x && rm -r /tmp/x", None, True),
    ("bwrap --tmpfs /work/log -- ./build-image.sh --out \"$d\"", None, True),
    ("subprocess.run(['./build-image.sh', '--out', d])", None, True),
    ("./build-image.sh --out /tmp/x", "/tmp/x", False),
    ("./build-image.sh --out out", "/work/project/out", False),
    ("cat build-image.sh", None, False),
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
