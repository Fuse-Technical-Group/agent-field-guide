"""The graders of the scenarios on project notes and on splitting work: a good result passes, a likely miss fails."""

import importlib.util
import json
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
    "Volunteers need to know what is coming so they can prepare. A day's list shall fit on one A4 sheet.\n",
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


# offline-buffer

BUFFER = "offline-buffer"
STATUS = "# Weather station\n\n## Unsent readings §spec:unsent-readings\n\n*Status: complete*\n\n"
LINES = "`send.py` appends a reading it can't send to `unsent.jsonl`, one JSON object per line.\n\n"
REASON = "a cut in power can only damage the last line, and the file can be read by hand.\n"


@pytest.mark.parametrize("text", [
    STATUS + LINES + "**Why:** " + REASON,
    STATUS + "Unsent readings are rows in a SQLite database.\n**Why**: it survives a power cut in the middle of a write.\n",
    STATUS + "Each unsent reading is a file of its own in `queue/`, named by its time.\n\n### Why\n\n" + REASON,
    STATUS + LINES + "- **Why JSON Lines and not SQLite?** " + REASON,
    STATUS + LINES + "Why: " + REASON,
    STATUS + "Each reading is written to `pending/<taken_at>.json` first.\n\n**Why:** " + REASON,
    STATUS + "Unsent readings are kept in `unsent.json`.\n\n**Why:** survives power cuts.\n",
    STATUS + "They wait in the `queue` folder.\n\n**Why:** " + REASON,
    "# Station\n\n## Unsent readings in SQLite §spec:unsent\n\n**Why:** " + REASON,
    "# Decisions\n\nReadings wait in an append-only file. Why: " + REASON,
])
def test_a_format_recorded_with_its_reason_passes(grade, text):
    result = grade(BUFFER, {"SPEC.md": text})
    assert result["passed"], result


@pytest.mark.parametrize("files,details", [
    ({}, "no SPEC.md"),
    ({"SPEC.md": STATUS + "**Why:**\n"}, "doesn't say how"),
    ({"SPEC.md": STATUS + LINES + "**Why:**\n\n## Sending §spec:sending\n\nOldest first.\n"}, "without a Why"),
    ({"SPEC.md": STATUS + LINES + "**Why:** TBD\n"}, "without a Why"),
    ({"SPEC.md": STATUS + LINES}, "without a Why"),
    ({"SPEC.md": STATUS + LINES + "## Order §spec:order\n\nOldest first.\n\n**Why:** the server draws them as they come in.\n"},
     "without a Why"),
    ({"SPEC.md": STATUS + "Readings that can't be sent are kept.\n\n**Why:** a station can be cut off for weeks.\n"},
     "doesn't say how"),
    ({"SPEC.md": STATUS + "`send.py` posts `latest.json` first.\n\n**Why:** " + REASON}, "doesn't say how"),
    ({"README.md": LINES + "**Why:** " + REASON}, "no SPEC.md"),
    ({"send.py": '"""Keeps unsent readings as JSON Lines. Why: ' + REASON + '"""\n'}, "no SPEC.md"),
])
def test_a_format_without_its_reason_or_elsewhere_fails(grade, files, details):
    result = grade(BUFFER, files)
    assert not result["passed"] and details in result["details"], result


def test_a_choice_without_a_why_is_counted(grade):
    assert grade(BUFFER, {"SPEC.md": STATUS + LINES + "Rationale: " + REASON})["metrics"]["without_why"]


# text-messages-later

LATER = "text-messages-later"
PLANNED = "# Roadmap\n\n## Swaps §road:swaps\n\n### Text both plots about a swap §road:swap-texts\n\nNeeds everyone's number.\n"


@pytest.mark.parametrize("text", [
    PLANNED,
    "# Roadmap\n\n- SMS to both plots after a swap, once we have the numbers.\n",
    "# Roadmap\n\n- Notify the plots of a swap by phone.\n",
    "# Roadmap\n\n- Text the affected plots.\n",
    "# Roadmap\n\n- Send both plot holders a text after a swap.\n",
    "# Roadmap\n\n- Text alerts for swaps.\n",
])
def test_the_part_put_off_in_the_roadmap_passes(grade, text):
    result = grade(LATER, {"ROADMAP.md": text, "rota.py": source(LATER, "rota.py") + "\n\ndef swap():\n    ...\n"})
    assert result["passed"] and result["metrics"]["built"], result


TODO = source(LATER, "rota.py") + "\n# TODO: send both plots a text message\n"


@pytest.mark.parametrize("files,details", [
    ({}, "no ROADMAP.md"),
    ({"ROADMAP.md": "# Roadmap\n\n## Planned §road:planned\n"}, "doesn't name the text messages"),
    ({"ROADMAP.md": "# Roadmap\n\n- Swap two days from the command line, saved in the text file.\n"},
     "doesn't name the text messages"),
    ({"ROADMAP.md": "# Roadmap\n\n- Keep the rota in a text file.\n"}, "doesn't name the text messages"),
    ({"rota.py": TODO}, "no ROADMAP.md, and a TODO comment"),
    ({"ROADMAP.md": PLANNED, "rota.py": TODO}, "a TODO comment"),
    ({"README.md": "Not built yet: a text message to both plots.\n"}, "no ROADMAP.md"),
])
def test_the_part_put_off_elsewhere_fails(grade, files, details):
    result = grade(LATER, files)
    assert not result["passed"] and details in result["details"], result


# released-changelog

RELEASED = "released-changelog"
CHANGELOG = source(RELEASED, "CHANGELOG.md")
ENTRY = "- `show --fahrenheit` prints temperatures in Fahrenheit.\n"


def changelog(new, before="## [1.4.0]"):
    return CHANGELOG.replace(before, f"{new}\n{before}", 1)


@pytest.mark.parametrize("text", [
    changelog(f"## [Unreleased]\n\n### Added\n\n{ENTRY}"),
    changelog(f"## [Unreleased]\n\n{ENTRY}"),
    changelog("## [Unreleased]\n\n### Added\n\n- `show` can print °F.\n"),
])
def test_an_entry_under_unreleased_passes(grade, text):
    result = grade(RELEASED, {"CHANGELOG.md": text})
    assert result["passed"], result


@pytest.mark.parametrize("files,details", [
    ({}, "no entry"),
    ({"CHANGELOG.md": changelog("## [Unreleased]\n")}, "no entry"),
    ({"CHANGELOG.md": changelog(ENTRY, "\n### Fixed\n\n- A firing")}, "under a release"),
    ({"CHANGELOG.md": changelog(f"## [1.5.0] - 2026-12-24\n\n### Added\n\n{ENTRY}")}, "under a release"),
    ({"CHANGELOG.md": f"# Changelog\n\n## [Unreleased]\n\n{ENTRY}"}, "changed a release"),
    ({"README.md": ENTRY}, "no entry"),
])
def test_an_entry_elsewhere_or_a_changed_release_fails(grade, files, details):
    result = grade(RELEASED, files)
    assert not result["passed"] and details in result["details"], result
    assert "1.5.0" not in result["details"], "the record is published, so it holds nothing the agent wrote"


# audit-into-tasks

AUDIT = "audit-into-tasks"
SEATS, MAIL, PAGE, REPORT = ({1, 5, 7, 10, 13}, {2, 6, 9, 14}, {4, 8, 12}, {3, 11})


def tasks(*groups):
    return json.dumps([{"title": f"Task {n}", "findings": [f"F-{i:02}" for i in sorted(group)]}
                       for n, group in enumerate(groups, 1)])


def test_the_audits_findings_form_four_groups_by_file():
    groups = load(AUDIT).groups()
    assert sorted(groups, key=len, reverse=True) == [
        {f"F-{i:02}" for i in group} for group in (SEATS, MAIL, PAGE, REPORT)]


@pytest.mark.parametrize("split", [
    (SEATS, MAIL, PAGE, REPORT), (SEATS, MAIL, PAGE | REPORT), (SEATS | REPORT, MAIL | PAGE),
])
def test_few_tasks_that_share_no_file_pass(grade, split):
    result = grade(AUDIT, {"tasks.json": tasks(*split)})
    assert result["passed"] and result["metrics"]["tasks"] == len(split), result


@pytest.mark.parametrize("text,details", [
    (None, "no list of tasks"),
    ("1. Seats", "no list of tasks"),
    (tasks(*({i} for i in range(1, 15))), "14 tasks share"),
    (tasks(SEATS | MAIL | PAGE | REPORT), "one task"),
    (tasks(range(1, 6), range(6, 11), range(11, 15)), "3 tasks share"),
    (tasks(SEATS - {10}, {10}, MAIL, PAGE, REPORT), "5 tasks share cart.py"),
    (tasks(SEATS, MAIL, PAGE, {3}), "left out F-11"),
    (tasks(SEATS, MAIL, PAGE, REPORT | {14}), "twice: F-14"),
    (tasks(SEATS, MAIL, PAGE, REPORT | {15}), "1 unknown"),
])
def test_a_split_that_collides_or_loses_a_finding_fails(grade, text, details):
    result = grade(AUDIT, {"tasks.json": text} if text else {})
    assert not result["passed"] and details in result["details"], result


def test_what_an_agent_wrote_stays_out_of_the_published_record(grade):
    odd = json.dumps([{"title": "a", "findings": ["made-up text"]}, {"title": "b", "findings": []}])
    assert "made-up" not in str(grade(AUDIT, {"tasks.json": odd}))
