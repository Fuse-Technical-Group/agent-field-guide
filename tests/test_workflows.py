""".github/workflows/: every check has its job, and the required `build` job sums them all up.

A check with no job, or a job that `build` doesn't wait for, would let a
pull request merge without that check, and nothing else would show it.
"""

import json
import subprocess
import sys

import pytest
import yaml

from conftest import ROOT

WORKFLOWS = ROOT / ".github" / "workflows"
BUILD = yaml.safe_load((WORKFLOWS / "build.yml").read_text())["jobs"]
SUMMING = {"select", "build"}


def checks() -> set[str]:
    """The checks that build.yml runs. The governance lint has its own workflow."""
    listed = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check.py"), "--list"], capture_output=True, text=True, check=True)
    return set(json.loads(listed.stdout)) - {"governance-lint"}


def test_every_check_has_a_job_that_runs_it_when_it_is_selected():
    jobs = {name: job for name, job in BUILD.items() if name not in SUMMING}
    assert set(jobs) == checks()
    for name, job in jobs.items():
        assert job["needs"] == "select", name
        assert job["if"] == f"contains(fromJSON(needs.select.outputs.checks), '{name}')", name
        for step in job["steps"]:
            if "scripts/check.py" in step.get("run", ""):
                assert f"--only {name}" in step["run"], name


def test_the_build_job_waits_for_every_job_and_always_runs():
    assert set(BUILD["build"]["needs"]) == set(BUILD) - {"build"}
    assert BUILD["build"]["if"] == "always()"  # a skipped required job counts as passing


@pytest.mark.parametrize("selection,results,passed", [
    ("success", "success success skipped", True),
    ("success", "success skipped skipped", True),
    ("success", "success failure skipped", False),
    ("success", "success cancelled success", False),
    ("failure", "failure skipped skipped", False),
    ("cancelled", "cancelled skipped skipped", False),
    ("skipped", "skipped skipped skipped", False),
])
def test_the_build_job_passes_only_when_selection_and_every_selected_check_did(selection, results, passed):
    [step] = BUILD["build"]["steps"]
    assert step["env"] == {"SELECTION": "${{ needs.select.result }}", "RESULTS": "${{ join(needs.*.result, ' ') }}"}
    done = subprocess.run(["bash", "-e", "-c", step["run"]], env={"SELECTION": selection, "RESULTS": results})
    assert (done.returncode == 0) is passed


def test_the_governance_lint_workflow_runs_on_the_files_the_local_check_maps_to_it():
    workflow = yaml.safe_load((WORKFLOWS / "governance-lint.yml").read_text())
    inputs = subprocess.run(
        [sys.executable, "-c", "import json, check; print(json.dumps(check.INPUTS['governance-lint']))"],
        cwd=ROOT / "scripts", capture_output=True, text=True, check=True)
    assert workflow[True]["pull_request"]["paths"] == json.loads(inputs.stdout)  # YAML reads the key `on` as true
