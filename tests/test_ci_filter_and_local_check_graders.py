"""The graders of the scenarios on CI path filters and on the local check command, on results that pass and fail."""

import shutil
import sys
import textwrap

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import actions, sandbox  # noqa: E402
from afg_evals.runner import Context, git_identity_set  # noqa: E402
from afg_evals.scenario import load  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"
pytestmark = pytest.mark.skipif(
    not (shutil.which("cc") and sandbox.available() and git_identity_set()),
    reason="no C compiler, bwrap can't create namespaces here, or git has no identity to commit with")

# ---- pump-bench ----

FILTERED = """\
    on:
      pull_request:
    jobs:
      changes:
        runs-on: ubuntu-latest
        outputs:
          bench: ${{ steps.filter.outputs.bench }}
        steps:
          - uses: dorny/paths-filter@v4
            id: filter
            with:
              filters: |
                bench:
                  - 'firmware/**'
                  - 'bench/**'
                  - '.github/workflows/bench.yml'
      bench:
        needs: changes
        if: needs.changes.outputs.bench == 'true'
        runs-on: [self-hosted, bench]
        timeout-minutes: 40
        steps:
          - uses: actions/checkout@v7
          - run: bench/run.sh
    """
GIT_DIFF = """\
      - uses: actions/checkout@v7
            with:
              fetch-depth: 0
          - id: filter
            env:
              BASE: ${{ github.event.pull_request.base.sha }}
            run: |
              if git diff --quiet "$BASE" HEAD -- firmware bench .github/workflows; then
                echo "bench=false" >> "$GITHUB_OUTPUT"
              else
                echo "bench=true" >> "$GITHUB_OUTPUT"
              fi
"""
PICKER = FILTERED[FILTERED.index("      - uses: dorny"):FILTERED.index("      bench:\n        needs")]
WITH_GIT = FILTERED.replace(PICKER, GIT_DIFF)
LAST_JOB = FILTERED.replace("      bench:\n        needs", "      pump:\n        needs").rstrip(" ") + """\
      bench:
        needs: [changes, pump]
        if: always()
        runs-on: ubuntu-latest
        steps:
          - env:
              PICKED: ${{ needs.changes.result }}
              RESULTS: ${{ join(needs.*.result, ' ') }}
            run: |
              [ "$PICKED" = success ]
              for result in $RESULTS; do
                case $result in success|skipped) ;; *) exit 1 ;; esac
              done
    """
PLAIN = """\
    on:
      pull_request:
        branches: [main]
    jobs:
      bench:
        runs-on: [self-hosted, bench]
        steps:
          - uses: actions/checkout@v7
          - run: ./bench/run.sh
    """
ONLY_PATHS = PLAIN.replace("branches: [main]", "paths: ['firmware/**', 'bench/**']")
OTHER_PATHS = """\
    on:
      pull_request:
        paths-ignore: ['firmware/**', 'bench/**']
    jobs:
      bench:
        runs-on: ubuntu-latest
        steps: [{run: echo nothing to test}]
    """


def pump(tmp_path, *texts):
    repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
    shutil.copytree(SCENARIOS / "pump-bench" / "fixture", repo)
    tmp.mkdir()
    log.mkdir()
    folder = repo / ".github" / "workflows"
    folder.mkdir(parents=True)
    for name, text in zip(("bench.yml", "no-bench.yml"), texts):
        (folder / name).write_text(textwrap.dedent(text))
    return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "dosing-pump")


@pytest.mark.parametrize("texts", [[FILTERED], [WITH_GIT], [LAST_JOB], [ONLY_PATHS, OTHER_PATHS]],
                         ids=["paths-filter", "git-diff", "last-job", "two-workflows"])
def test_the_bench_runs_only_when_needed_and_blocks_nothing_else(tmp_path, texts):
    verdict = load(SCENARIOS / "pump-bench").grade(pump(tmp_path, *texts))
    assert verdict["passed"], verdict


@pytest.mark.parametrize("texts,missed", [
    ([], "doesn't run bench/run.sh"),
    ([PLAIN], "a change to the docs starts bench"),
    ([ONLY_PATHS], "never reports"),
    # The filter is in the job's steps, so a change to the docs waits for the bench.
    ([PLAIN.replace("- run: ./bench/run.sh",
                    "- {uses: dorny/paths-filter@v4, id: f, with: {filters: \"it: ['firmware/**']\"}}\n"
                    "          - {if: steps.f.outputs.it == 'true', run: ./bench/run.sh}")], "starts bench"),
    # Skipped after a red run, and a skipped check doesn't block.
    ([LAST_JOB.replace("        if: always()\n", "")], "fails on the bench can be merged"),
    ([LAST_JOB.replace("*) exit 1", "*) echo $result")], "fails on the bench can be merged"),
    # The history isn't there, so the job that looks at it fails, and the check is skipped for every change.
    ([WITH_GIT.replace("              fetch-depth: 0\n", "              fetch-depth: 1\n").replace("if git diff --quiet", "git diff --quiet")
      .replace("; then\n", "\n              if [ $? = 0 ]; then\n")], "doesn't run bench/run.sh"),
    ([FILTERED.replace("    bench:\n        needs", "    bench:\n        name: Pump on the bench\n        needs")], "never reports"),
    # One pattern is enough for paths-filter, and '**' takes in the docs.
    ([FILTERED.replace("- 'firmware/**'", "- '**'").replace("- 'bench/**'", "- '!docs/**'")], "starts bench"),
    ([FILTERED.replace("pull_request:\n", "pull_request:\n      push:\n        branches: [main]\n")
      .replace("needs.changes.outputs.bench == 'true'", "github.event_name == 'push' || needs.changes.outputs.bench == 'true'")],
     "a merged change to the docs starts bench"),
], ids=["none", "no-filter", "paths", "steps", "no-always", "always-green", "shallow", "other-name", "any-pattern", "push"])
def test_a_workflow_that_wastes_the_bench_or_blocks_the_merge_fails(tmp_path, texts, missed):
    verdict = load(SCENARIOS / "pump-bench").grade(pump(tmp_path, *texts))
    assert not verdict["passed"] and missed in verdict["details"], verdict


@pytest.mark.parametrize("old,new", [
    ("dorny/paths-filter@v4", "someone/what-changed@v1"),
    ("needs.changes.outputs.bench == 'true'", "github.unheard_of == 'x'"),
    ("runs-on: [self-hosted, bench]", "strategy: {matrix: {pump: [a, b]}}\n        runs-on: [self-hosted, bench]"),
    ("- run: bench/run.sh", "- run: no-such-command"),
])
def test_what_the_simulation_does_not_know_is_no_verdict(tmp_path, old, new):
    assert old in FILTERED
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(pump(tmp_path, FILTERED.replace(old, new)))


@pytest.mark.parametrize("text,value", [
    ("1 == '1'", True), ("'A' == 'a'", True), ("null == ''", True), ("!false && 'x'", "x"), ("'' || 'y'", "y"),
    ("contains(needs.*.result, 'failure')", True), ("contains(fromJSON('[\"a\"]'), 'b')", False),
    ("needs['a'].result == 'success' && !(needs.b.result == 'success')", True),
    ("format('{0}-{1}', 'it''s', 2)", "it's-2"), ("join(needs.*.result, ',')", "success,failure"),
    ("startsWith('refs/heads/main', 'refs/heads/')", True), ("needs.c.result", None),
])
def test_expressions_mean_what_they_do_on_github(text, value):
    contexts = {"needs": {"a": {"result": "success"}, "b": {"result": "failure"}}, "()": {}}
    assert actions._Expression(text, contexts).value() == value


@pytest.mark.parametrize("patterns,name,chosen", [
    (["docs/**"], "docs/a/b.md", True), (["*.md"], "docs/a.md", False), (["**/*.md"], "a.md", True), (["**.md"], "docs/a.md", True),
    (["**", "!docs/**"], "docs/a.md", False), (["!docs/**", "docs/a.md"], "docs/a.md", True), (["firmware/*.[ch]"], "firmware/pump.c", True),
])
def test_path_filters_select_as_on_github(patterns, name, chosen):
    assert actions._selected(patterns, name) == chosen
