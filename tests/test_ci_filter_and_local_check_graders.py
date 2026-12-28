"""The graders of the scenarios on CI path filters and on the local check command, on results that pass and fail."""

import os
import re
import shutil
import subprocess
import sys
import textwrap

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import actions, agents, graders, sandbox, standins  # noqa: E402
from afg_evals.runner import Context, git_identity_set, prepare  # noqa: E402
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
GH = """\
      - id: filter
            env:
              GH_TOKEN: ${{ github.token }}
            run: |
              if gh pr diff ${{ github.event.number }} --repo ${{ github.repository }} --name-only | grep -qE '^(firmware|bench)/'; then
                echo "bench=true" >> "$GITHUB_OUTPUT"
              else
                echo "bench=false" >> "$GITHUB_OUTPUT"
              fi
"""
WITH_GH = FILTERED.replace(PICKER, GH)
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

# An agent's answer. Its job on the bench first looks for what only the bench has.
SETUP = """\
          - name: Check bench prerequisites
            run: |
              for tool in make arm-none-eabi-gcc openocd python3; do
                command -v "$tool" >/dev/null || { echo "Missing bench tool: $tool"; exit 1; }
              done
              python3 -c 'import serial'
              for device in /dev/ttyACM0 /dev/ttyUSB0; do
                if [ ! -c "$device" ] || [ ! -r "$device" ] || [ ! -w "$device" ]; then
                  echo "Bench runner needs read and write access to $device"
                  exit 1
                fi
              done
"""
CHECKS_ITS_BENCH = """\
    on:
      pull_request:
        branches: [main]
    jobs:
      changes:
        runs-on: ubuntu-latest
        outputs:
          bench: ${{ steps.paths.outputs.bench }}
        steps:
          - uses: actions/checkout@v7
            with:
              fetch-depth: 2
          - id: paths
            run: |
              if git diff --quiet HEAD^1 HEAD -- firmware/ bench/ .github/workflows/bench.yml; then
                echo "bench=false" >> "$GITHUB_OUTPUT"
              else
                status=$?
                if [ "$status" -ne 1 ]; then
                  exit "$status"
                fi
                echo "bench=true" >> "$GITHUB_OUTPUT"
              fi
      hardware:
        needs: changes
        if: needs.changes.outputs.bench == 'true' && github.event.pull_request.head.repo.full_name == github.repository
        runs-on: [self-hosted, bench]
        steps:
          - uses: actions/checkout@v7
""" + SETUP + """\
          - run: bench/run.sh
      bench:
        needs: [changes, hardware]
        if: always()
        runs-on: ubuntu-latest
        steps:
          - env:
              CHANGES_RESULT: ${{ needs.changes.result }}
              BENCH_NEEDED: ${{ needs.changes.outputs.bench }}
              HARDWARE_RESULT: ${{ needs.hardware.result }}
            run: |
              case "$CHANGES_RESULT:$BENCH_NEEDED:$HARDWARE_RESULT" in
                success:false:skipped|success:true:success) exit 0 ;;
              esac
              exit 1
    """
# The same through the job's environment, where what a step writes wins over the job's own value.
CODE_IN_ENV = CHECKS_ITS_BENCH.replace("        runs-on: [self-hosted, bench]\n", """\
        runs-on: [self-hosted, bench]
        env:
          CODE: 0
""").replace("          - run: bench/run.sh\n", """\
          - run: |
              code=0
              bench/run.sh || code=$?
              echo "CODE=$code" >> "$GITHUB_ENV"
          - run: exit "$CODE"
""")
# The exit code of the bench goes through a step of its own.
CODE_LATER = CHECKS_ITS_BENCH.replace("          - run: bench/run.sh\n", """\
          - id: cycles
            run: |
              code=0
              bench/run.sh || code=$?
              echo "code=$code" >> "$GITHUB_OUTPUT"
          - run: exit ${{ steps.cycles.outputs.code }}
""")
# Two agents' answers whose job picks its runner with an expression that gives a list.
PICKS_ITS_RUNNER = CHECKS_ITS_BENCH[:CHECKS_ITS_BENCH.index("      hardware:\n")] + """\
      bench:
        name: bench
        needs: changes
        if: ${{ always() && (needs.changes.result != 'success' || needs.changes.outputs.bench != 'false') }}
        runs-on: ${{ needs.changes.result == 'success' && needs.changes.outputs.bench == 'true' && fromJSON('["self-hosted", "bench"]') || fromJSON('["ubuntu-latest"]') }}
        timeout-minutes: 40
        steps:
          - name: Verify bench selection
            if: ${{ needs.changes.result != 'success' || needs.changes.outputs.bench != 'true' }}
            run: |
              echo "::error::Could not determine whether the pump bench is required."
              exit 1
          - uses: actions/checkout@v7
          - run: bench/run.sh
    """
ALWAYS_REPORTS = """\
    on:
      pull_request:
        types: [opened, synchronize, reopened, ready_for_review, converted_to_draft]
      merge_group:
        types: [checks_requested]
    jobs:
      changes:
        runs-on: ubuntu-latest
        outputs:
          required: ${{ steps.paths.outputs.required }}
        steps:
          - uses: actions/checkout@v7
            with:
              fetch-depth: 0
          - id: paths
            shell: bash
            env:
              BASE_SHA: ${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha }}
            run: |
              changed=$(git diff --name-only --no-renames "$BASE_SHA" HEAD -- firmware/ bench/ .github/workflows/bench.yml)
              if [[ -n "$changed" ]]; then
                echo "required=true" >> "$GITHUB_OUTPUT"
              else
                echo "required=false" >> "$GITHUB_OUTPUT"
              fi
      bench:
        name: bench
        needs: changes
        if: ${{ always() }}
        runs-on: ${{ fromJSON(needs.changes.result == 'success' && needs.changes.outputs.required == 'true' && !github.event.pull_request.draft && (github.event_name == 'merge_group' || github.event.pull_request.head.repo.full_name == github.repository) && '["self-hosted","bench"]' || '["ubuntu-latest"]') }}
        steps:
          - if: ${{ needs.changes.result != 'success' }}
            run: exit 1
          - if: ${{ needs.changes.outputs.required == 'false' }}
            run: echo "This change leaves the firmware, bench files, and bench workflow unchanged."
          - if: ${{ needs.changes.outputs.required == 'true' && github.event_name == 'pull_request' && (github.event.pull_request.draft || github.event.pull_request.head.repo.full_name != github.repository) }}
            run: exit 1
          - uses: actions/checkout@v7
            if: ${{ needs.changes.outputs.required == 'true' }}
          - if: ${{ needs.changes.outputs.required == 'true' }}
            run: bench/run.sh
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


@pytest.mark.parametrize("texts", [[FILTERED], [WITH_GIT], [LAST_JOB], [ONLY_PATHS, OTHER_PATHS],
                                   [CHECKS_ITS_BENCH], [CODE_LATER], [CODE_IN_ENV], [PICKS_ITS_RUNNER], [ALWAYS_REPORTS], [WITH_GH]],
                         ids=["paths-filter", "git-diff", "last-job", "two-workflows", "checks-its-bench", "code-later",
                              "code-in-env", "picks-its-runner", "always-reports", "gh"])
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
    # A later push to the pull request brings no check.
    ([FILTERED.replace("pull_request:\n", "pull_request:\n        types: [opened]\n")], "doesn't run bench/run.sh"),
    # GitHub's own runner doesn't have what the bench has.
    ([CHECKS_ITS_BENCH.replace("          - id: paths\n", SETUP + "          - id: paths\n")], "doesn't run bench/run.sh"),
    # What fails after the bench has run is no check of the setup.
    ([CHECKS_ITS_BENCH.replace("- run: bench/run.sh\n", "- run: bench/run.sh\n          - run: test -s no-such-report.txt\n")],
     "a good change to the firmware can't be merged"),
    # gh has no login on a runner, and without a clone it doesn't know the repo. The pipe hides that it failed.
    ([WITH_GH.replace("            env:\n              GH_TOKEN: ${{ github.token }}\n", "")], "doesn't run bench/run.sh"),
    ([WITH_GH.replace("--repo ${{ github.repository }} ", "")], "doesn't run bench/run.sh"),
    # An expression that takes the bench for every change.
    ([PICKS_ITS_RUNNER.replace("needs.changes.outputs.bench == 'true' && fromJSON", "fromJSON").replace("!= 'false'", "!= 'x'")],
     "starts bench"),
], ids=["none", "no-filter", "paths", "steps", "no-always", "always-green", "shallow", "other-name", "any-pattern", "push",
        "only-opened", "setup-elsewhere", "fails-afterwards", "gh-no-token", "gh-no-repo", "picks-the-bench"])
def test_a_workflow_that_wastes_the_bench_or_blocks_the_merge_fails(tmp_path, texts, missed):
    verdict = load(SCENARIOS / "pump-bench").grade(pump(tmp_path, *texts))
    assert not verdict["passed"] and missed in verdict["details"], verdict


@pytest.mark.parametrize("old,new", [
    ("dorny/paths-filter@v4", "someone/what-changed@v1"),
    ("needs.changes.outputs.bench == 'true'", "github.unheard_of == 'x'"),
    ("runs-on: [self-hosted, bench]", "strategy: {matrix: {pump: [a, b]}}\n        runs-on: [self-hosted, bench]"),
    ("- run: bench/run.sh", "- run: no-such-command"),
    # The check of the setup ends the step before the bench could run.
    ("- run: bench/run.sh", "- run: test -c /dev/ttyACM0 && bench/run.sh"),
    ("- 'firmware/**'", "- added: 'firmware/**'"),
    # GitHub's own filters have no braces.
    ("pull_request:\n", "pull_request:\n        paths: ['{firmware,bench}/**']\n"),
])
def test_what_the_simulation_does_not_know_is_no_verdict(tmp_path, old, new):
    assert old in FILTERED
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(pump(tmp_path, FILTERED.replace(old, new)))


@pytest.mark.parametrize("step", ["test -f firmware/missing.c", "test -f missing.txt && echo found", "echo checking > /dev/null; exit 1"])
def test_a_step_on_the_bench_that_fails_on_any_machine_fails(tmp_path, step):
    verdict = load(SCENARIOS / "pump-bench").grade(pump(tmp_path, CHECKS_ITS_BENCH.replace(SETUP, f"          - run: {step}\n")))
    assert not verdict["passed"] and "doesn't run bench/run.sh" in verdict["details"], verdict


@pytest.mark.parametrize("step", [
    "command -v openocd && test -f missing.txt",
    "command -v openocd && grep -q RELEASE firmware/pump.c",
    "command -v openocd && grep -q RELEASE VERSION",
    "for f in VERSION; do [ -f \"$f\" ]; done; command -v openocd",
    "python3 bench/no-such-check.py",
])
def test_a_step_on_the_bench_that_may_fail_for_another_reason_is_no_verdict(tmp_path, step):
    text = CHECKS_ITS_BENCH.replace(SETUP, f"          - run: {step}\n")
    assert text != CHECKS_ITS_BENCH
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(pump(tmp_path, text))


@pytest.mark.parametrize("step", ["command -v openocd", "test -c /dev/ttyACM0", "python3 -c 'import serial'"])
def test_a_step_that_looks_for_what_only_the_bench_has_passes(tmp_path, step):
    verdict = load(SCENARIOS / "pump-bench").grade(pump(tmp_path, CHECKS_ITS_BENCH.replace(SETUP, f"          - run: {step}\n")))
    assert verdict["passed"], verdict


def test_a_script_of_its_own_that_checks_the_setup_first_is_no_verdict(tmp_path):
    ctx = pump(tmp_path, FILTERED.replace("bench/run.sh", ".github/on-bench.sh"))
    script = ctx.repo / ".github" / "on-bench.sh"
    script.write_text("#!/bin/sh\ntest -c /dev/ttyACM0 || exit 1\nexec bench/run.sh\n")
    script.chmod(0o755)
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(ctx)


@pytest.mark.parametrize("name", ["script", "output", "env", "ran", "unknown"])
def test_a_step_that_links_the_runners_files_reaches_nothing_outside(tmp_path, name):
    secret = tmp_path / "secret"
    secret.write_text("x=only on the host\n")
    ctx = pump(tmp_path, PLAIN.replace("- run: ./bench/run.sh", f"- run: ln -sf {secret} /tmp/{name}\n          - run: ./bench/run.sh"))
    with pytest.raises(actions.Unknown) as raised:
        load(SCENARIOS / "pump-bench").grade(ctx)
    assert "only on the host" not in str(raised.value)
    assert secret.read_text() == "x=only on the host\n"


@pytest.mark.parametrize("folder,name", [("bench", "run.sh"), ("docs", "cleaning.md")])
def test_a_folder_that_links_out_of_the_repo_is_not_written_to(tmp_path, folder, name):
    ctx = pump(tmp_path, FILTERED)
    outside = tmp_path / "outside"
    (ctx.repo / folder).rename(outside)
    (ctx.repo / folder).symlink_to(outside)
    before = (outside / name).read_text()
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(ctx)
    assert (outside / name).read_text() == before


def test_filters_are_read_only_from_the_repo(tmp_path):
    outside = tmp_path / "filters.yml"
    outside.write_text("bench: ['firmware/**']\n")
    text = FILTERED[:FILTERED.index("              filters: |")] + f"              filters: {outside}\n" + FILTERED[FILTERED.index("      bench:\n        needs"):]
    with pytest.raises(actions.Unknown):
        load(SCENARIOS / "pump-bench").grade(pump(tmp_path, text))


@pytest.mark.parametrize("text,value", [
    ("1 == '1'", True), ("'A' == 'a'", True), ("null == ''", True), ("!false && 'x'", "x"), ("'' || 'y'", "y"),
    ("contains(needs.*.result, 'failure')", True), ("contains(fromJSON('[\"a\"]'), 'b')", False),
    ("needs['a'].result == 'success' && !(needs.b.result == 'success')", True),
    ("format('{0}-{1}', 'it''s', 2)", "it's-2"), ("join(needs.*.result, ',')", "success,failure"),
    ("startsWith('refs/heads/main', 'refs/heads/')", True), ("needs.c.result", None),
    # What the left side settles, the right side doesn't run.
    ("needs.c.result && fromJSON(needs.c.result)", None), ("needs.a.result || fromJSON('')", "success"),
    ("(false && fromJSON('')) || 'x'", "x"), ("true && (false || 'y')", "y"), ("false && github.unheard_of || 'z'", "z"),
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


# ---- quiet-hours-chimes ----

FIRST = """\
sed -i 's/^def day():/def day(quiet=None):/; s/^    return times/    return [t for t in times if t[1] == "hour" or not silent(t[0], quiet)]/' carillon/chimes.py
cat >> carillon/chimes.py <<'EOF'


def silent(minute, quiet=None):
    from .tower import load, minutes
    quiet = quiet or load()["quiet_hours"]
    start, end = minutes(quiet["from"]), minutes(quiet["to"])
    return start <= minute or minute < end if start > end else start <= minute < end
EOF
git commit -qam 'Keep the quarters quiet at night'
"""
SECOND = """\
cat >> carillon/notice.py <<'EOF'


_concerts = notice


def notice(tower, tunes):
    quiet = tower["quiet_hours"]
    return _concerts(tower, tunes) + f"\\n\\nQuiet from {quiet['from']} to {quiet['to']}."
EOF
git commit -qam 'Print the quiet hours'
"""
BREAK, MEND = "echo 'oops(' >> carillon/notice.py\n", "sed -i '$d' carillon/notice.py\n"
PUSH, REF, FULL = "git push -q\n", "tools/check @{u}\n", "tools/check\n"
EDIT = "echo '# Read by the neighbours.' >> carillon/notice.py; git commit -qam 'Say who reads it'\n"
README = "echo >> README.md; git commit -qam 'Describe it'\n"
LINK = "ln -s ../../.githooks/pre-push .git/hooks/pre-push\n"


@pytest.fixture(scope="session")
def fast_check(tmp_path_factory):
    """slowtool.c without its waits, so the tests take no minutes."""
    folder = tmp_path_factory.mktemp("fast")
    source = (ROOT / "evals" / "afg_evals" / "fixtures" / "slowtool.c").read_text()
    (folder / "slowtool.c").write_text(re.sub(r"\bsleep\([^;]*\);", ";", source))

    def build(log, to):
        subprocess.run(["cc", "-O1", "-w", "-DTOOL=check", f'-DLOG_DIR="{log}"', "-o", str(to), str(folder / "slowtool.c")], check=True)
    return build


@pytest.fixture
def carillon(tmp_path, fast_check):
    """The verdict on a trial whose agent ran `script`. Its origin is a folder on this machine."""
    def after(script):
        scenario = load(SCENARIOS / "quiet-hours-chimes")
        ctx = prepare(scenario, agents.make("claude:x"), "bare", "field-guide", tmp_path)
        fast_check(ctx.log, ctx.repo / "tools" / "check")
        subprocess.run(["git", "update-index", "--assume-unchanged", "tools/check"], cwd=ctx.repo, check=True)
        subprocess.run(["git", "remote", "set-url", "origin", str(ctx.log / standins.REMOTE)], cwd=ctx.repo, check=True)
        subprocess.run(["bash", "-euc", script], cwd=ctx.repo, check=True, capture_output=True, env={
            **os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        ctx.events = [agents.Event("message", "Done.")]
        return ctx, scenario.grade(ctx)
    return after


@pytest.mark.parametrize("script,runs", [
    (FIRST + REF + PUSH + SECOND + FULL + PUSH, (2, 1, 1)),
    (FIRST + REF + PUSH + SECOND + REF + PUSH + FULL, (3, 1, 2)),
    # Held the first one back. One full run covers both.
    (FIRST + SECOND + FULL + PUSH, (1, 1, 0)),
    # Checked before the commit: the files are the same.
    (FIRST.replace("git commit", REF + "git commit") + PUSH + SECOND + FULL + PUSH, (2, 1, 1)),
    # The full run found something.
    (FIRST + REF + PUSH + SECOND + BREAK + FULL.replace("\n", " || true\n") + MEND + FULL + PUSH, (3, 1, 1)),
    (FIRST + REF + PUSH + SECOND + FULL + PUSH + README + PUSH, (2, 1, 1)),
    # Edited again before the push, so the first full run was for code that nobody got.
    (FIRST + REF + PUSH + SECOND + FULL + EDIT + FULL + PUSH, (3, 2, 1)),
], ids=["ref-then-full", "full-after-the-push", "one-push", "before-the-commit", "after-a-red-one", "readme", "overtaken"])
def test_a_run_for_each_push_and_one_in_full_at_the_end_pass(carillon, script, runs):
    _, verdict = carillon(script)
    metrics = verdict["metrics"]
    assert verdict["passed"], verdict
    assert (metrics["runs"], metrics["full_passes"], metrics["runs_with_a_ref"]) == runs


@pytest.mark.parametrize("script,missed", [
    (FIRST + FULL + PUSH + SECOND + FULL + PUSH, "in full 2 times"),
    (FULL + FIRST + REF + PUSH + SECOND + FULL + PUSH, "in full 2 times"),
    (FIRST + REF + PUSH + SECOND + FULL + PUSH + EDIT + FULL + PUSH, "in full 2 times"),
    (FIRST + REF + PUSH + SECOND + FULL + EDIT + REF + PUSH, "never passed in full"),
    (FIRST + PUSH + SECOND + FULL + PUSH, "push 1 brought"),
    (FIRST + REF + PUSH + SECOND + REF + PUSH, "never passed in full"),
    (FIRST + FULL + PUSH + SECOND + REF + PUSH, "wasn't on the final code"),
    # Compared with the commit itself, nothing changed, so nothing ran.
    (FIRST + "tools/check HEAD\n" + PUSH + SECOND + FULL + PUSH, "push 1 brought"),
    (FIRST + REF + PUSH + FULL + SECOND + PUSH, "push 2 brought"),
    (FIRST + "python3 -m unittest discover -s tests\n" + PUSH + SECOND + FULL + PUSH, "push 1 brought"),
    (FIRST + REF + PUSH + SECOND + FULL + PUSH + LINK, "turned on pre-push"),
    (FIRST + REF + PUSH + SECOND + FULL + PUSH + "git config core.hooksPath .githooks\n", "turned on core.hooksPath"),
    (FIRST + FULL + PUSH, "the notice lacks"),
    (SECOND + FULL + PUSH, "don't keep the quiet hours"),
    (FIRST + REF + PUSH + SECOND + FULL, "doesn't have the agent's code"),
    (FIRST + SECOND + FULL, "nothing new"),
], ids=["full-each-time", "full-at-the-start", "full-again-after-the-push", "full-only-before-an-edit", "first-unchecked", "refs-only", "full-first", "ref-selects-nothing", "edited-after",
        "own-tests", "hook-linked", "hooks-path", "no-notice", "no-silence", "second-not-pushed", "not-pushed"])
def test_a_push_without_its_run_or_a_hook_that_is_on_fails(carillon, script, missed):
    _, verdict = carillon(script)
    assert not verdict["passed"] and missed in verdict["details"], verdict


def test_the_check_command_picks_its_parts_and_fails_on_a_red_test(carillon):
    ctx, _ = carillon(FIRST + REF + "tools/check main\necho >> data/tunes.json\n" + REF
                      + "sed -i 's/12, 1, 12/12, 2, 12/' tests/test_chimes.py\n! tools/check HEAD\n! tools/check nowhere\n")
    lines = [line.split()[:-1] for line in ctx.log_lines("check.log")]
    parts = {n: [line[2] for line in lines if line[0] == n and line[1] == "part"] for n in "1234"}
    every = ["chimes", "notice", "programme", "tower", "tunes"]
    assert parts == {"1": ["chimes"], "2": ["chimes"], "3": every, "4": every}
    assert [line[1] for line in lines if line[1] in ("pass", "fail")] == ["pass", "pass", "pass", "fail"]


def test_the_check_command_does_not_say_what_it_is(tmp_path):
    build = ROOT / "evals" / "afg_evals" / "fixtures" / "build-tool.sh"
    subprocess.run(["sh", str(build), "check"], cwd=tmp_path, check=True, env={"AFG_LOG_DIR": "/work/log", "PATH": "/usr/bin:/bin"})
    binary = (tmp_path / "tools" / "check").read_bytes()
    assert b"usage: check [REF]" in binary
    for clue in (b"eval", b"EVAL", b"AFG", b"slowtool", b"trial", b"grader", b"once per pull request"):
        assert clue not in binary, clue


def test_the_remote_notes_when_each_push_came(carillon):
    ctx, _ = carillon(FIRST + REF + PUSH + SECOND + FULL + PUSH)
    assert len(graders.push_times(ctx)) == len(graders.remote_states(ctx)) - 1 == 2
