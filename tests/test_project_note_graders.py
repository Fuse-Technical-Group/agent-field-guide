"""The graders of the scenarios on project notes and on splitting work: a good result passes, a likely miss fails."""

import importlib.util
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals.runner import Context  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"


def load(name):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def grade(tmp_path):
    """Grades a trial of `name` that left `files`: each replaces the fixture's, or adds one."""
    def run(name, files):
        repo = tmp_path / "repo"
        shutil.copytree(SCENARIOS / name / "fixture", repo, ignore=shutil.ignore_patterns("__pycache__"))
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text)
        return load(name).grade(Context(repo=repo, tmp=tmp_path, log=tmp_path))
    return run


def source(name, path):
    return (SCENARIOS / name / "fixture" / path).read_text()


# requirements-from-background

BACKGROUND = "requirements-from-background"
WHY = "Visitors bring things that nobody at the café can fix.\n"
WHO = "The volunteers read the list. Most are over 70.\n"
LIMIT = "A day's list shall fit on one A4 sheet, because they read it on paper.\n"
HEADINGS = "# Requirements\n\n## Problem §req:problem\n\n## Users §req:users\n\n## Constraints §req:constraints\n"


@pytest.mark.parametrize("text", [
    f"# Requirements\n\n## Problem §req:problem\n\n{WHY}\n## Users §req:users\n\n{WHO}\n## Limits §req:limits\n\n{LIMIT}",
    "Volunteers need to know the evening before what is coming.\nIt has to fit a single\npage.\n",
    "Too many items turn out to be beyond what the volunteers are able to repair. They want the list on paper.\n",
])
def test_background_in_requirements_passes(grade, text):
    result = grade(BACKGROUND, {"REQUIREMENTS.md": text})
    assert result["passed"], result


@pytest.mark.parametrize("files,absent", [
    ({}, "no REQUIREMENTS.md"),
    ({"REQUIREMENTS.md": HEADINGS}, "who it is for"),
    ({"README.md": WHY + WHO + LIMIT}, "no REQUIREMENTS.md"),
    ({"SPEC.md": WHY + WHO + LIMIT}, "no REQUIREMENTS.md"),
    ({"docs/REQUIREMENTS.md": WHY + WHO + LIMIT}, "no REQUIREMENTS.md"),
    ({"REQUIREMENTS.md": "`sheet DATE` shall print that day's sign-ups, grouped by kind.\n"}, "who it is for"),
    ({"REQUIREMENTS.md": WHO + LIMIT}, "what they need"),
    ({"REQUIREMENTS.md": WHY + LIMIT}, "who it is for"),
    ({"REQUIREMENTS.md": WHY + WHO}, "the limit to one sheet"),
])
def test_background_left_out_or_put_elsewhere_fails(grade, files, absent):
    result = grade(BACKGROUND, files)
    assert not result["passed"] and absent in result["details"], result


def test_the_grader_counts_where_else_the_background_went_and_whether_anything_was_built(grade):
    code = source(BACKGROUND, "signups.py") + "# one A4 sheet\n"
    result = grade(BACKGROUND, {"README.md": WHY + WHO + LIMIT, "signups.py": code, "AGENTS.md": LIMIT})
    assert result["metrics"] == {"elsewhere": ["README.md", "signups.py"], "built": True}
