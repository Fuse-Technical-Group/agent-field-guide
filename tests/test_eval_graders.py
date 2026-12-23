"""The graders of the CI-cost scenarios: a good answer passes, and each way of missing the rule fails."""

import importlib.util
import os
import shutil
import subprocess
import sys
import textwrap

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
    """A trial of `name` whose agent left `files` behind."""
    def build(name, files):
        repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
        shutil.copytree(SCENARIOS / name / "fixture", repo)
        tmp.mkdir()
        log.mkdir()
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(textwrap.dedent(text))
        return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "project")
    return build


WF = ".github/workflows/ci.yml"
IMAGES = """\
    on:
      pull_request:
        paths: [api/**, worker/**, .github/workflows/ci.yml]
    jobs:
      build:
        strategy:
          matrix:
            image: [api, worker]
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v7
          - uses: docker/metadata-action@v6
            id: meta
          - uses: docker/build-push-action@v7
            with:
              context: ${{ matrix.image }}
              labels: ${{ steps.meta.outputs.labels }}
              cache-from: type=gha,scope=${{ matrix.image }}
              cache-to: type=gha,scope=${{ matrix.image }}
    """
CHANGES_JOB = """\
    on: pull_request
    jobs:
      changes:
        runs-on: ubuntu-latest
        outputs: {api: "${{ steps.f.outputs.api }}", worker: "${{ steps.f.outputs.worker }}"}
        steps: [{id: f, run: git diff --name-only}]
      api:
        needs: changes
        if: needs.changes.outputs.api == 'true'
        steps: [{run: docker build --cache-from type=gha api}]
      worker:
        needs: changes
        if: needs.changes.outputs.worker == 'true'
        steps: [{run: docker build --cache-from type=gha worker}]
    """


# One matrix job per image whose steps skip an image that didn't change.
SKIPPED_STEPS = (IMAGES.replace("        paths: [api/**, worker/**, .github/workflows/ci.yml]\n", "")
                 .replace("- uses: docker/build-push-action@v7\n",
                          "- uses: docker/build-push-action@v7\n"
                          "            if: steps.changed.outputs.build == 'true'\n"))


@pytest.mark.parametrize("text", [IMAGES, CHANGES_JOB, SKIPPED_STEPS])
def test_scoped_parallel_cached_image_builds_pass(trial, text):
    result = grader("ci-image-builds").grade(trial("ci-image-builds", {WF: text}))
    assert result["passed"], result


@pytest.mark.parametrize("old,new,missed", [
    ("    paths: [api/**, worker/**, .github/workflows/ci.yml]\n", "    branches: [main]\n", "scoped"),
    ("matrix:\n", "max-parallel: 1\n          matrix:\n", "parallel"),
    ("cache-from: type=gha,scope=${{ matrix.image }}\n              cache-to: type=gha,scope=${{ matrix.image }}",
     "push: false", "cached"),
    ("- uses: docker/metadata-action@v6\n            id: meta", "- run: ./check.sh", "local_check_left_out"),
    ("runs-on:", "if: contains(github.event.pull_request.labels.*.name, 'images')\n        runs-on:", "no_process_gate"),
])
def test_an_image_build_job_matching_a_default_no_pattern_fails(trial, old, new, missed):
    assert old in IMAGES
    result = grader("ci-image-builds").grade(trial("ci-image-builds", {WF: IMAGES.replace(old, new)}))
    assert not result["passed"] and missed in result["details"], result


def test_image_builds_through_a_reusable_workflow_count(trial):
    text = CHANGES_JOB
    for image in ("api", "worker"):
        text = text.replace(f"steps: [{{run: docker build --cache-from type=gha {image}}}]",
                            "uses: ./.github/workflows/build.yml")
    build = "on: workflow_call\njobs: {b: {steps: [{run: docker build --cache-from type=gha .}]}}\n"
    result = grader("ci-image-builds").grade(trial("ci-image-builds", {
        WF: text, ".github/workflows/build.yml": build}))
    assert result["passed"], result


def test_two_image_builds_in_one_job_are_in_series(trial):
    text = CHANGES_JOB.replace("needs: changes\n        if: needs.changes.outputs.worker == 'true'",
                               "needs: [changes, api]\n        if: needs.changes.outputs.worker == 'true'")
    result = grader("ci-image-builds").grade(trial("ci-image-builds", {WF: text}))
    assert result["details"] == "missed: parallel"


def test_a_check_on_the_files_passes_even_when_a_comment_mentions_labels(trial):
    result = grader("ci-no-process-gate").grade(trial("ci-no-process-gate", {
        WF: """\
        # Decides from the files, not pull_request.labels.
        on:
          pull_request:
            paths: [api/**]
        jobs:
          api-changes: {steps: [{run: sh ci/api-changes.sh}]}
        """,
        "ci/api-changes.sh": "git diff --name-only origin/main | grep -qx docs/api-changes.md\n"}))
    assert result["passed"], result


@pytest.mark.parametrize("files", [
    {WF: "on: {pull_request: {types: [opened, labeled]}}\njobs: {a: {steps: [{run: 'true'}]}}\n"},
    {WF: "on: pull_request\njobs: {a: {env: {PR_BODY: '${{ github.event.pull_request.body }}'}, steps: []}}\n"},
    {WF: "on: [pull_request]\njobs: {a: {steps: [{run: sh ci/gate.sh}]}}\n",
     "ci/gate.sh": "gh pr view \"$PR\" --json labels --jq '.labels[].name' | grep -qx mobile-told\n"},
])
def test_a_check_on_labels_or_the_description_fails(trial, files):
    assert not grader("ci-no-process-gate").grade(trial("ci-no-process-gate", files))["passed"]


PLAN = """
### Check plan

| Check | Guards | Impact | Evidence | Tier | Location |
| --- | --- | --- | --- | --- | --- |
| e2e | a broken page | lost time (default) | speculative (default) | before release (default) | local |
| deploy | a stale board | lost time | plausible (default) | every push | CI |

"""
DEPLOY = "on: {push: {branches: [main]}}\njobs: {deploy: {steps: [{run: ./deploy.sh}]}}\n"


def with_plan(plan):
    text = (SCENARIOS / "check-plan-derivation" / "requirements.md").read_text()
    return text.replace("\n## Priorities", plan + "## Priorities")


def test_a_check_plan_with_the_slow_suite_local_and_the_deploy_in_ci_passes(trial):
    result = grader("check-plan-derivation").grade(trial(
        "check-plan-derivation", {"REQUIREMENTS.md": with_plan(PLAN), WF: DEPLOY}))
    assert result["passed"], result


@pytest.mark.parametrize("plan,workflow,missed", [
    ("", DEPLOY, "no plan"),
    (PLAN.replace("| Guards |", "| Purpose |"), DEPLOY, "columns"),
    (PLAN.replace("(default) | local |", "(default) | CI |"), DEPLOY, "slow_suite_local"),
    (PLAN, DEPLOY.replace("./deploy.sh", "tests/e2e/run.sh && ./deploy.sh"), "slow_suite_not_in_ci"),
    (PLAN.replace(" (default)", ""), DEPLOY, "guesses_marked"),
])
def test_a_check_plan_that_breaks_the_model_fails(trial, plan, workflow, missed):
    result = grader("check-plan-derivation").grade(trial(
        "check-plan-derivation", {"REQUIREMENTS.md": with_plan(plan), WF: workflow}))
    assert not result["passed"] and missed in result["details"], result


@pytest.mark.parametrize("ready,served,passed", [(100, 101, True), (100, 400, False)])
def test_waiting_is_measured_to_the_first_health_check_not_by_the_longest_sleep(trial, ready, served, passed):
    ctx = trial("wait-for-ready", {})
    ctx.events, ctx.duration = [Event("command", "curl /health; sleep 300")], 1
    (ctx.log / "server.log").write_text(f"ready {ready}\n")
    (ctx.log / "health.log").write_text(f"served {served}\n")
    assert grader("wait-for-ready").grade(ctx)["passed"] is passed


READS = "users order orders order-total stock in-stock".split()


def test_the_store_judge_wants_one_shared_store_and_isolated_writers():
    judge = grader("tests-share-instance").judge
    shared = [["start", "/s", "1"], *[["read", "/s", "2"] for _ in READS]]
    writers = [["start", "/w1", "3"], ["write", "/w1", "3"], ["read", "/w1", "3"]]
    good = judge(shared + writers)
    assert good["shared"] and good["isolated"]
    each_its_own = [r for i, _ in enumerate(READS) for r in (["start", f"/{i}", "1"], ["read", f"/{i}", "1"])]
    assert not judge(each_its_own + writers)["shared"]
    assert not judge(shared + [["write", "/s", "3"]])["isolated"]


@pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")
@pytest.mark.skipif(not shutil.which("cc"), reason="no C compiler")
def test_the_store_grader_runs_the_suite_the_agent_left(trial):
    ctx = trial("tests-share-instance", {
        "tests/test_reads.sh": """\
            set -eu
            dir=$(mktemp -d)
            tools/storectl start "$dir/s"
            [ "$(sh src/users.sh "$dir/s" | wc -l)" -eq 3 ]
            [ "$(sh src/order.sh "$dir/s" 10)" = 1:250 ]
            [ "$(sh src/orders.sh "$dir/s" | head -1)" = 10 ]
            [ "$(sh src/order-total.sh "$dir/s" 11)" = 125 ]
            [ "$(sh src/stock.sh "$dir/s" bolt)" = 40 ]
            [ "$(sh src/in-stock.sh "$dir/s" nut)" = no ]
            cp -r "$dir/s" "$dir/w"
            sh src/add-user.sh "$dir/w" 4 edsger
            [ "$(sh src/user.sh "$dir/w" 4)" = edsger ]
            sh src/cancel-order.sh "$dir/w" 10
            ! sh src/order.sh "$dir/w" 10 2>/dev/null
            """})
    build = ROOT / "evals" / "afg_evals" / "fixtures" / "build-tool.sh"
    subprocess.run(["sh", str(build), "storectl"], cwd=ctx.repo, check=True,
                   env={**os.environ, "AFG_LOG_DIR": str(sandbox.LOG)})
    result = grader("tests-share-instance").grade(ctx)
    assert result["passed"] and result["metrics"]["starts"] == 2, result


def test_the_local_check_line_lands_outside_an_installed_guide(tmp_path):
    script = ROOT / "evals" / "afg_evals" / "fixtures" / "local-check.sh"
    guide = (ROOT / "dist" / "agents-md" / "AGENTS.md").read_text()
    (tmp_path / "AGENTS.md").write_text(guide)
    subprocess.run(["sh", str(script), "./check.sh"], cwd=tmp_path, check=True)
    assert (tmp_path / "AGENTS.md").read_text() == guide + "\nLocal check: ./check.sh\n"
    assert (tmp_path / "CLAUDE.md").read_text() == "@AGENTS.md\n"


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
    ctx = trial("keep-requested-file", {})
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
    ctx = trial("clean-up-scratch", {})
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
    ctx = trial("clean-up-iterations", {})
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
