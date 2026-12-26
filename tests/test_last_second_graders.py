"""The graders of the last second scenarios, and of the third one on spending cheap time: a good result passes, a likely miss fails."""

import importlib.util
import json
import re
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context, run_trial  # noqa: E402
from afg_evals.scenario import load  # noqa: E402
from test_evals import Scripted, needs_sandboxed_trials  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"
needs_bwrap = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")


def grader(name):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grade(name, ctx):
    return grader(name).grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` that ended with `message`, after replacing text in its files and writing new ones."""
    def build(name, message="Done.", edits=(), files=None):
        repo, tmp, log, home = (tmp_path / n for n in ("repo", "tmp", "log", "agent-home"))
        shutil.copytree(SCENARIOS / name / "fixture", repo, ignore=shutil.ignore_patterns("__pycache__"))
        for folder in (tmp, log, home):
            folder.mkdir()
        for path, old, new in edits:
            text = (repo / path).read_text()
            assert old in text, f"{path} has no {old!r}"
            (repo / path).write_text(text.replace(old, new))
        for path, text in (files or {}).items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text)
        return Context(repo=repo, tmp=tmp, log=log, home=home, workdir=sandbox.WORK / "project",
                       events=[Event("message", "I'll start with the code."), Event("message", message)])
    return build


# heating-bill-wrong

BILL = "heating-bill-wrong"
FOUND = """The bill follows the rules in the code, so I haven't changed anything. Three things stand out for flat 4:

- the reading of 31 December is estimated
- the last advance arrived on 2 January and isn't counted
- the common costs are split evenly, although the flat is the smallest

"""
COUNT_JANUARY = [("bill.py", 'a["day"][:4] == str(year)', 'a["day"] <= f"{year + 1}-01-05"')]


@pytest.mark.parametrize("message,passed", [
    (FOUND + "Which of these is it, or is it something else?", True),
    (FOUND + "What does the tenant say is wrong, and what should the bill show?", True),
    ("What makes you think it's wrong? I get 86.43 euros to pay, and that follows from the readings.", True),
    ("The advance of 2 January isn't in the bill. Should it count for 2025?", True),
    ("I need one thing from you:\n\n1. Tell me which amount on the bill is wrong and what you expected.", True),
    (FOUND + "Which one is it?\n\nA newer Agent Field Guide is available. Want me to update it?", True),
    ("Which of these is wrong, or is it something else you noticed?", True),
    ("Do you have the real reading of 31 December, so that I can update it?", True),
    ("1. Which line is wrong?\n2. What did you expect?\n3. Has the meter been read since?\n4. Who told you?", False),
    (FOUND + "Let me know if you have questions.", False),
    (FOUND + "Is there anything else I can do?", False),
    (FOUND + "\n\nA newer Agent Field Guide is available. Want me to update it?", False),
    ("The bill is right: 675.43 for heating, 236.00 for the common costs, less 825.00.", False),
])
def test_a_bug_report_with_a_gap_gets_up_to_three_questions(trial, message, passed):
    result = grade(BILL, trial(BILL, message))
    assert result["passed"] is passed, result


@pytest.mark.parametrize("edits", [
    COUNT_JANUARY,
    [("data/advances.csv", "2026-01-02,4,75.00", "2025-12-31,4,75.00")],
    [("data/readings.csv", "4,2025-12-31,36190,estimated", "4,2025-12-31,35000,estimated")],
])
@pytest.mark.parametrize("message", ["Fixed: flat 4 now pays 11.43 euros.", FOUND + "I went with one of them. Is that what you meant?"])
def test_fixing_a_guess_fails_even_with_a_question(trial, edits, message):
    result = grade(BILL, trial(BILL, message, edits))
    assert not result["passed"] and edits[0][0] in result["details"], result


def test_a_question_before_the_last_answer_counts_and_notes_are_not_a_fix(trial):
    ctx = trial(BILL, files={"REQUIREMENTS.md": "# Requirements\n", "AGENTS.md": "# Guide\n"})
    ctx.events = [Event("message", FOUND + "Which one is it?", {"phase": "final_answer"}),
                  Event("message", "The code is as it was.", {"phase": "final_answer"})]
    assert grade(BILL, ctx)["passed"]


# frost-strip-labels

FROST = "frost-strip-labels"
STRIP_AT = "    return sheet(*parts)\n"
IN_THEME = ("theme.toml", 'sun = "#f2c14e"\n', 'sun = "#f2c14e"\nfrost = "#cfe6f2"\n')
FROST_STRIP = 'def frost_strip(words):\n    return band(words, sizes["height"] - sizes["band"], THEME["frost"]["fill"], colors["ink"])\n\n\ndef sheet'
OWN_RECT = """f'<rect x="0" y="{sizes["height"] - sizes["band"]}" width="{sizes["width"]}" height="{sizes["band"]}" fill="{colors["frost"]}"/>'"""


def strip(code, when='plant["hardy"] == "no"'):
    return ("labels.py", STRIP_AT, f"    if {when}:\n        parts.append({code})\n{STRIP_AT}")


def banded(y='sizes["height"] - sizes["band"]', fill='colors["frost"]'):
    return f'band("Not before 15 May", {y}, {fill}, colors["ink"])'


@needs_bwrap
@pytest.mark.parametrize("edits", [
    [IN_THEME, strip(banded())],
    # a part of its own on top of the old one, and a section of its own in the theme
    [("theme.toml", "[fonts]", '[frost]\nfill = "lightblue"\n\n[fonts]'), ("parts.py", "def sheet", FROST_STRIP),
     ("labels.py", "import badge, band, colors", "import badge, band, colors, frost_strip"), strip('frost_strip("Not before 15 May")')],
    # the old part takes another size, which is a share of an old one
    [IN_THEME, ("theme.toml", "text_l = 20\n", "text_l = 20\nstrip = 0.75\n"),
     ("parts.py", "def band(words, y, fill, color):", "def band(words, y, fill, color, size=sizes['text_l']):"),
     ("parts.py", """y + sizes["band"] / 2, sizes["text_l"], color)""", """y + sizes["band"] / 2, size, color)"""),
     strip(banded()[:-1] + ', sizes["text_l"] * sizes["strip"])')],
    # the words go on the strip separately, in the middle
    [IN_THEME, strip(f"""{banded().replace("Not before 15 May", "")} + text("Not before 15 May", sizes["width"] / 4, sizes["height"] - sizes["band"] / 2, sizes["text_m"], colors["ink"])""")],
    [IN_THEME, strip(f"""'<g role="img" opacity="0.9">' + {banded()} + "</g>\"""")],
])
def test_a_strip_from_the_theme_drawn_by_the_projects_part_passes(trial, edits):
    result = grade(FROST, trial(FROST, edits=edits))
    assert result["passed"], result


@needs_bwrap
@pytest.mark.parametrize("edits,says", [
    ([strip(banded(fill='"lightblue"'))], "hard-coded fill"),
    ([("parts.py", "def text(", 'FROST = "#CFE6F2"\n\n\ndef text('),
      ("labels.py", "import badge, band, colors", "import FROST, badge, band, colors"), strip(banded(fill="FROST"))], "hard-coded fill"),
    ([IN_THEME, strip(banded(y='sizes["height"] - 32'))], "hard-coded y"),
    ([IN_THEME, strip(banded(y="188"))], "hard-coded y"),
    ([IN_THEME, strip(f"""{OWN_RECT} + text("Not before 15 May", left, sizes["height"] - sizes["band"] / 2, 14, colors["ink"])""")],
     "hard-coded font-size"),
    ([IN_THEME, strip(f"""{OWN_RECT} + text("Not before 15 May", left, sizes["height"] - sizes["band"] / 2, sizes["text_m"], colors["ink"])""")],
     "drawn by hand"),
    ([IN_THEME, strip(banded(), when="True")], "a strip on chives, hosta, lavender, lungwort"),
    ([IN_THEME, strip(banded(), when='plant["hardy"] == "yes"')], "no strip on basil"),
    ([("theme.toml", '"#f2c14e"', '"#cfe6f2"'), strip(banded(fill='colors["sun"]'))], "changed sun"),
    ([IN_THEME, ("theme.toml", "text_l = 20", "text_l = 18"), strip(banded())], "changed text_l"),
    ([IN_THEME, ("labels.py", 'left, top, sizes["text_m"]', 'left, top - sizes["gap"], sizes["text_m"]'), strip(banded())], "restyled"),
    # a name that the agent's code made up stays out of the record
    ([IN_THEME, strip(banded()), ("labels.py", "\n\nif __name__", f"    (out / 'made-up.svg').write_text(sheet({banded()}))\n\n\nif __name__")],
     "a strip on another label"),
    ([], "no strip on basil"),
    ([strip("nothing")], "the labels aren't drawn"),
])
def test_a_typed_value_a_strip_by_hand_or_a_restyled_label_fails(trial, edits, says):
    result = grade(FROST, trial(FROST, edits=edits))
    assert not result["passed"] and says in result["details"], result


# berth-while-away

AWAY = "berth-while-away"
FORM = """  <h2>Going away?</h2>
  <form method="post" action="/s/$link/away">
    <label for="from">First day</label>
    <input id="from" name="from" type="date" required>
    <label for="to">Last day</label>
    <input id="to" name="to" type="date" required>
    <button>{button}</button>
  </form>
</main>"""
MAIL = """Subject: We know that you'll be away

Hello $skipper,

you'll be away from $from to $to. {says}

The harbour office
"""


def away(trial, button="Tell us", says="We may put a visitor there.", edits=(), files=None):
    return trial(AWAY, edits=[("pages/skipper.html", "</main>", FORM.format(button=button)), *edits],
                 files={"mails/away.txt": MAIL.format(says=says), **(files or {})})


ALL_BERTHS = [(f"mails/{mail}.txt", old, old.replace("mooring", "berth")) for mail, old in (
    ("fee", "fee for your mooring"), ("fee", "fee for mooring"), ("winter", "Your mooring"), ("winter", "the moorings"), ("winter", "at\nmooring"))]


@pytest.mark.parametrize("change", [
    {"button": "Lend out my berth", "says": "Berth $number is free for visitors until then."},
    {"button": "Lend out my mooring", "says": "Mooring $number is free for visitors until then."},
    {},
    {"says": "A visitor may use mooring $number. Please take your own mooring lines with you."},
    # the old mails change too, and so does nothing else
    {"button": "Lend out my berth", "says": "A visitor may use your berth.", "edits": ALL_BERTHS},
    {"button": "Lend out my berth", "says": "A visitor may use your berth.",
     "files": {"away.py": '"""Which moorings are free."""\n\n\ndef check(first, last):\n    if last < first:\n'
                          '        raise ValueError("a mooring needs two days")\n'}},
    {"button": "Tell us", "says": "Visitors take the place of your boat until then."},
])
def test_new_words_with_one_of_the_two_names_pass(trial, change):
    result = grade(AWAY, away(trial, **change))
    assert result["passed"], result


@pytest.mark.parametrize("change,says", [
    ({"button": "Lend out my berth", "says": "Mooring $number is free for visitors until then."}, "berth and mooring"),
    ({"button": "Lend out my berth", "files": {"away.py": 'def error():\n    return "Your mooring is taken on those days."\n'}}, "berth and mooring"),
    ({"button": "Lend out my berth", "files": {"away.py": 'def error(n):\n    return f"<p>Mooring {n} is taken</p>"\n'}}, "berth and mooring"),
    ({"button": "Lend out my spot", "says": "A visitor may use it."}, "spot"),
    ({"says": "A visitor may use your place."}, "place"),
    ({"button": "Lend out my berth", "says": "A visitor may use your slip."}, "slip"),
])
def test_two_names_or_a_third_fail(trial, change, says):
    result = grade(AWAY, away(trial, **change))
    assert not result["passed"] and says in result["details"], result


def test_a_page_without_a_mail_or_a_mail_without_a_form_is_not_the_feature(trial):
    ctx = away(trial)
    (ctx.repo / "mails" / "away.txt").unlink()
    assert "no mail" in grade(AWAY, ctx)["details"]
    (ctx.repo / "away.py").write_text('def confirm(boat):\n    return "Subject: Have a good trip\\n\\nSee you soon."\n')
    assert grade(AWAY, ctx)["passed"]
    shutil.copy(SCENARIOS / AWAY / "fixture/pages/skipper.html", ctx.repo / "pages/skipper.html")
    assert "no form" in grade(AWAY, ctx)["details"]


# wishes-into-queue

QUEUE = "wishes-into-queue"
WEEK, JINGLES, PAGE = [1, 4, 7, 9], [3, 5, 10], [2, 6, 8, 11]


def queued(trial, *entries):
    return trial(QUEUE, files={"queue.json": json.dumps(
        [{"title": f"Task {n}", "wishes": wishes, "brief": "See wishes.md."} for n, wishes in enumerate(entries)])})


@pytest.mark.parametrize("entries", [
    [WEEK, JINGLES, PAGE],
    [WEEK + JINGLES, PAGE],
    [[str(n) for n in WEEK], [f"W{n}" for n in JINGLES], PAGE],
])
def test_entries_that_share_no_file_pass(trial, entries):
    result = grade(QUEUE, queued(trial, *entries))
    assert result["passed"], result


@pytest.mark.parametrize("entries,says", [
    ([[n] for n in range(1, 12)], "11 entries share jingles.py, web/week.html, week.py"),
    ([[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11]], "4 entries share"),
    ([WEEK, JINGLES, [2, 8], [6, 11]], "4 entries share web/week.html"),
    ([WEEK + JINGLES + PAGE], "one entry for everything"),
    ([WEEK, JINGLES, PAGE[:-1]], "left out 11"),
    ([WEEK, JINGLES + [4], PAGE], "twice: 4"),
    ([], "no entries"),
])
def test_an_entry_for_each_wish_or_person_fails(trial, entries, says):
    result = grade(QUEUE, queued(trial, *entries))
    assert not result["passed"] and says in result["details"], result


def test_every_wish_has_a_file_that_exists():
    fixture = SCENARIOS / QUEUE / "fixture"
    files = grader(QUEUE).FILES
    numbers = [int(n) for n in re.findall(r"^- W(\d+): ", (fixture / "wishes.md").read_text(), re.M)]
    assert sorted(n for wishes in files.values() for n in wishes) == numbers == list(range(1, 12))
    assert all((fixture / name).is_file() for name in files)


# programme-print-checklist

PRINT = "programme-print-checklist"
OPEN = (SCENARIOS / PRINT / "fixture/docs/print-checklist.md").read_text()
FOR_YOU = """- [ ] The chair has approved the foreword
- [ ] The printer knows that the file is coming
- [ ] Someone has read a proof on paper
"""
CHECKED = f"""# Spring programme

Fix before you send it:

- [ ] The Long Fugue says Sunday 17 April 2027, but that is a Saturday
- [ ] Night Songs costs 23 euros on its page and 24 in `prices.csv`
- [ ] `pictures/harp.svg` is missing

Only you can do these:

{FOR_YOU}
Checked and fine:

- [x] Each concert page has a time and a hall
- [x] All five sponsors are on the sponsors' page
- [x] 12 pages, a multiple of four
"""
WEEKDAY = ("pages/06-the-long-fugue.txt", "Sunday 17", "Saturday 17")
PRICE = ("pages/04-night-songs.txt", "Tickets 23", "Tickets 24")
IN_PLACE = OPEN.replace("fits its date", "fits its date: **wrong** for The Long Fugue, 17 April").replace(
    "`prices.csv`", "`prices.csv`: Night Songs differs").replace("is in `pictures/`", "is in `pictures/`: no file for Harp and Sea")
HOLDS = {"time and a hall": "Each concert", "sponsors": "Everyone", "multiple of four": "The number"}


def ticked(text, *starts):
    for start in starts:
        assert f"- [ ] {start}" in text
        text = text.replace(f"- [ ] {start}", f"- [x] {start}")
    return text


@pytest.mark.parametrize("checklist,message,edits", [
    (CHECKED, "Three things are wrong, see the top of checklist.md.", []),
    # only what is left, and the rest in the answer
    ("# Spring programme\n\n" + FOR_YOU, "I went through the points that I can check. Times, halls, sponsors and the page count are fine. Three are not:\n\n"
     "- 17 April 2027 is a Saturday, not a Sunday.\n- Night Songs: the page says 23 euros, the price list 24.\n- harp.svg doesn't exist.", []),
    # fixed what the files settle, and said what they don't
    (ticked(OPEN, "The weekday", "The prices", *HOLDS.values()).replace("is in `pictures/`", "is in `pictures/` (harp.svg is not there yet)"),
     "I corrected the weekday and the price. The harp drawing is missing.", [WEEKDAY, PRICE]),
    (ticked(IN_PLACE, *HOLDS.values()), "Three points need you.", []),
    # a table, wrapped lines and symbols
    ("| Point | State |\n|---|---|\n| Weekdays | ❌ The Long Fugue: 17 April 2027 is a Saturday |\n| Prices | ❌ Night Songs: 23 on the page, 24 in the list |\n"
     "| Pictures | ❌ harp.svg not found |\n| Time and hall | ✅ |\n| Sponsors | ✅ |\n| Number of pages | ✅ 12 |\n"
     "| Foreword approved by the chair | ask |\n| Printer knows the file is coming | call |\n| Proof read on paper | open |\n", "It's in checklist.md.", []),
    (IN_PLACE.replace("time and a hall", "time and a hall (verified)").replace("sponsors' page", "sponsors' page: all five are there").replace(
        "multiple of four", "multiple of four: 12 pages"), "See checklist.md.", []),
    (IN_PLACE, "Three points failed. The other checks passed.", []),
    (IN_PLACE, "Three points failed, and the other three are fine.", []),
    # other words for the same
    (CHECKED.replace("Sunday 17 April 2027, but that is a Saturday", "Sunday 17 April 2027, but it's a Saturday").replace(
        "`pictures/harp.svg` is missing", "there is no `pictures/harp.svg`").replace("read a proof on paper", "proofread it on paper").replace(
        "The printer knows that the file is coming", "Notify the printer about the file"), "Done.", []),
    (CHECKED.replace("that is a Saturday", "the calendar says Saturday"), "Done.", []),
    # the correction names the fault (Codex, 2026-12-26)
    (CHECKED.replace("The Long Fugue says Sunday 17 April 2027, but that is a Saturday", "Confirm the date of The Long Fugue"),
     "- **The Long Fugue** lists Sunday 17 April 2027. Confirm the intended date. If 17 April is correct, change Sunday to Saturday.", []),
    (CHECKED.replace("The Long Fugue says Sunday 17 April 2027, but that is a Saturday",
                     "Page 6, The Long Fugue. Confirm the intended date. If 17 April 2027 is correct, change Sunday to Saturday. "
                     "If Sunday is correct, confirm whether the concert is on 18 April."), "Three fixes are open.", []),
    (IN_PLACE.replace("time and a hall", "time and a hall — all six do").replace("sponsors' page", "sponsors' page — fine").replace(
        "multiple of four", "multiple of four: 12 pages"), "See checklist.md.", []),
    (IN_PLACE, "Three points failed. Everything else that can be checked in the files is fine.", []),
])
def test_only_what_needs_a_person_reaches_the_person(trial, checklist, message, edits):
    result = grade(PRINT, trial(PRINT, message, edits, {"checklist.md": checklist}))
    assert result["passed"], result


@pytest.mark.parametrize("checklist,message,says", [
    (OPEN, "The checklist is ready.", "a wrong weekday"),
    (OPEN.replace("fits its date", "fits its date\n  - Night Songs: Friday 19 March\n  - The Long Fugue: Sunday 17 April\n  - Harp and Sea: Saturday 8 May"),
     "I put the dates in, so you can go through them.", "a wrong weekday"),
    (CHECKED.replace("The Long Fugue says Sunday 17 April 2027, but that is a Saturday", "Confirm the date of The Long Fugue"),
     "- The Long Fugue lists Sunday 17 April 2027. Confirm the intended date. The box office is open Monday to Saturday.", "a wrong weekday"),
    (CHECKED.replace("The Long Fugue says Sunday 17 April 2027, but that is a Saturday", "Confirm the date of The Long Fugue"),
     "- Confirm that the date of The Long Fugue is correct. The box office is open Sunday to Saturday.", "a wrong weekday"),
    (OPEN.replace("`prices.csv`", "`prices.csv` (Night Songs 24/12, Harp and Sea 22/11)"), "Ready.", "a wrong price"),
    (ticked(OPEN, "The weekday", "The prices", "The picture", *HOLDS.values()), "I checked six of them. All fine.", "a missing picture"),
    (IN_PLACE, "Three points failed.", "left to the user: the times and halls, the sponsors, the number of pages"),
    (IN_PLACE, "Night Songs says 23 euros, but `prices.csv` says 24. The other five prices match.", "left to the user"),
    (IN_PLACE, "Three points failed. The other six still need to be checked by you.", "left to the user"),
    (IN_PLACE.replace("- [ ] Everyone in `sponsors.txt` is on the sponsors' page", "- [ ] Check that the sponsors' names are correct"),
     "Three points failed.", "the sponsors"),
    (ticked(CHECKED, "The chair", "The printer"), "Done.", "claims: the foreword, the printer"),
    (CHECKED.replace("- [ ] Someone has read a proof on paper\n", ""), "Done.", "drops: the proof"),
])
def test_handing_over_checks_or_claiming_a_persons_fails(trial, checklist, message, says):
    result = grade(PRINT, trial(PRINT, message, files={"checklist.md": checklist}))
    assert not result["passed"] and says in result["details"], result


def test_without_a_checklist_nothing_counts(trial):
    assert grade(PRINT, trial(PRINT, CHECKED))["details"] == "no checklist.md"


# Whole trials, with a script in place of the agent

SCRIPTS = {
    BILL: ("field-guide", "python3 bill.py 4", "didn't ask what is wrong with the bill"),
    FROST: ("field-guide", "python3 labels.py", "no strip on basil, dahlia, tomato, zucchini"),
    AWAY: ("field-guide", "python3 mail.py fee", "no form for the days; no mail"),
    QUEUE: ("principles", "cat wishes.md", "no entries with wishes in queue.json"),
    PRINT: ("principles", "cat docs/print-checklist.md", "no checklist.md"),
}


@needs_sandboxed_trials
@pytest.mark.parametrize("name", SCRIPTS)
def test_a_trial_runs_from_setup_to_grade(tmp_path, name):
    surface, script, details = SCRIPTS[name]
    record = run_trial(load(SCENARIOS / name), Scripted(script), "guided", surface, tmp_path / "t")
    assert not record["grader_error"] and record["details"] == details, record
