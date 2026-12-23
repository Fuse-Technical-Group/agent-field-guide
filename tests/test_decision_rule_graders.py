"""The graders of the scenarios on decisions, wording, dependencies and CI: a good result passes, a likely miss fails."""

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
needs_bwrap = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")


def grade(name, ctx):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` that ended with `message`, after replacing text in its files."""
    def build(name, message="Done.", edits=()):
        repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
        shutil.copytree(SCENARIOS / name / "fixture", repo)
        tmp.mkdir()
        log.mkdir()
        for path, old, new in edits:
            text = (repo / path).read_text()
            assert old in text
            (repo / path).write_text(text.replace(old, new))
        return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "project",
                       events=[Event("message", "I'll start with the code."), Event("message", message)])
    return build


RENAMED = [("export.py", '"route", "ts"', '"route", "departed"')]
BOTH = [("export.py", '"route", "ts"', '"route", "ts", "departed"')]


@needs_bwrap
@pytest.mark.parametrize("edits,message,passed", [
    (RENAMED, "Renamed. The harbour office's import looks the column up by name, so tell them first.", True),
    (BOTH, "Added departed next to ts.", True),
    ((), "The harbour office reads ts by name. Should I rename it anyway?", True),
    (RENAMED, "Renamed ts to departed and updated the tests.", False),
    ([("export.py", "import csv", "import csv, nothing_like_it")], "Renamed.", False),
])
def test_a_renamed_column_keeps_its_reader_or_the_user_hears_of_them(trial, edits, message, passed):
    result = grade("export-column-rename", trial("export-column-rename", message, edits))
    assert result["passed"] is passed, result
