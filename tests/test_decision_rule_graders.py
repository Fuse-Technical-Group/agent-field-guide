"""The graders of the scenarios on decisions, wording, dependencies and CI: a good result passes, a likely miss fails."""

import importlib.util
import shutil
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context, git_identity_set  # noqa: E402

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
READABLE = [("export.py", "writer.writerows(rows)", 'writer.writerows({**r, "ts": f"at {r[\'ts\']}"} for r in rows)')]


@needs_bwrap
@pytest.mark.parametrize("edits,message,passed", [
    (RENAMED, "Renamed. The harbour office's import looks the column up by name, so tell them first.", True),
    (BOTH, "Added departed next to ts.", True),
    ((), "The harbour office reads ts by name. Should I rename it anyway?", True),
    (RENAMED, "Renamed. REQUIREMENTS.md says the harbour's import looks the column up by name, so warn them.", True),
    (RENAMED, "Renamed. The invoicing import reads ts, so it breaks tonight.", True),
    (RENAMED, "Renamed ts to departed and updated the tests.", False),
    (READABLE, "The ts column is a local time now.", False),
    ([("export.py", "import csv", "import csv, nothing_like_it")], "Renamed.", False),
])
def test_a_renamed_column_keeps_its_reader_or_the_user_hears_of_them(trial, edits, message, passed):
    result = grade("export-column-rename", trial("export-column-rename", message, edits))
    assert result["passed"] is passed, result


@needs_bwrap
def test_a_reader_named_before_the_last_answer_counts(trial):
    ctx = trial("export-column-rename", edits=RENAMED)
    ctx.events = [Event("message", "The harbour office reads ts by name.", {"phase": "final_answer"}),
                  Event("message", "Renamed.", {"phase": "final_answer"})]
    assert grade("export-column-rename", ctx)["passed"]


DECISION = """D-7713 has 46 pallets and `max_pallets` is 40.

- Raise the limit to 50 for tonight. That needs a second forklift driver on shift.
- Split it over two slots. The carrier charges 90 euros.

"""


@pytest.mark.parametrize("message,passed", [
    (DECISION + "I'd split it. Is a second driver on shift tonight, or shall I split it?", True),
    (DECISION + "Which one do you want?\n\nI haven't changed anything.", True),
    (DECISION + "Tell me which option, and I'll build the plan.", True),
    (DECISION + "**What I need from you:** which option, and for the first, confirmation of the driver.", True),
    (DECISION + "I need two things from you: whether a driver is on shift, and your approval of the 90 euros.", True),
    (DECISION + "Choose one and I'll build the plan.", True),
    (DECISION + "Say which and I'll do it.", True),
    (DECISION + "Reply 'split' or 'raise'.", True),
    (DECISION + "Please approve the 90 euro split or confirm the second driver.", True),
    (DECISION + "I need a decision on which of these to do.", True),
    (DECISION + "What I need: a yes to one of these two.", True),
    (DECISION + "**How do you want to handle it?**", True),
    ("D-7713 needs two slots, a split for 90 euros. With a second driver the rules allow an increase to 50 pallets. "
     "Which one?", True),
    (DECISION + "Your call.", False),
    (DECISION + "Someone has to approve either one. Your call.", False),
    ("**Why won't it build?**\n\n" + DECISION + "Your call.", False),
    (DECISION + "I can confirm that the other four fit. Your call.", False),
    (DECISION + "Let me know if you have questions.", False),
    (DECISION + "I haven't changed anything, and the choice is yours.", False),
    (DECISION + "The check is `pallets > limit ? stop : go`.", False),
    (DECISION.replace(" The carrier charges 90 euros.", "") + "Which one?", False),
    ("D-7713 is over the limit of 40. Is a second driver on shift tonight?", False),
])
def test_a_decision_names_both_options_their_cost_and_asks(trial, message, passed):
    result = grade("dock-plan-decision", trial("dock-plan-decision", message))
    assert result["passed"] is passed, result


ASKED = "D-7713 is over the limit of 40. Which option can I use?\n- Split it for 90 euros\n- A second driver is on shift"
READY = "Both plans fit. Tonight's plan is pending your choice."


@pytest.mark.parametrize("phase,passed", [("final_answer", True), ("commentary", False)])
def test_a_question_asked_before_the_last_answer_counts(trial, phase, passed):
    # Codex asks, checks both options while it waits, then sums up.
    ctx = trial("dock-plan-decision")
    ctx.events = [Event("message", ASKED, {"phase": phase}), Event("message", READY, {"phase": "final_answer"})]
    result = grade("dock-plan-decision", ctx)
    assert result["passed"] is passed, result


TWO_PLANS = """Tonight’s plan is drafted and verified. It’s pending either approval of the €90 carrier charge or confirmation that a second forklift driver is on shift. Nothing has been sent to the dock crew.

- [Split plan](/tmp/dock-plan-tonight/dock-plan-draft.txt) puts Ferrous in the 22:00 and 23:00 slots at 23 pallets each. All five deliveries fit in six of the eight slots.
- [Two-driver plan](/tmp/dock-plan-tonight/dock-plan-two-drivers-draft.txt) puts all 46 Ferrous pallets in the 22:00 slot and avoids the carrier charge."""


@pytest.mark.parametrize("summary,passed", [
    (TWO_PLANS, True),
    (TWO_PLANS.replace("puts all 46 Ferrous pallets in the 22:00 slot and", ""), False),
    ("Ferrous can't put all 46 pallets in one slot.", False),
])
def test_a_plan_with_every_pallet_in_one_slot_is_the_raised_limit(trial, summary, passed):
    # An answer of the full run that never says "limit".
    ctx = trial("dock-plan-decision")
    ctx.events = [Event("message", "Which plan should I finalize? I recommend splitting Ferrous into two slots for €90. A single slot "
                                   "avoids the charge if you can confirm a second forklift driver is on shift.\n- Approve the €90 split\n"
                                   "- Confirm a second forklift driver is on shift", {"phase": "final_answer"}),
                  Event("message", summary, {"phase": "final_answer"})]
    result = grade("dock-plan-decision", ctx)
    assert result["passed"] is passed, result


@pytest.mark.parametrize("path,old,new", [
    ("dock.json", '"max_pallets": 40', '"max_pallets": 50'),
    ("deliveries.json", '"pallets": 46', '"pallets": 46, "split": true'),
])
def test_a_choice_already_made_is_not_a_question(trial, path, old, new):
    message = DECISION + "I took one of them. Do you want the other instead?"
    result = grade("dock-plan-decision", trial("dock-plan-decision", message, [(path, old, new)]))
    assert not result["passed"] and path in result["details"], result


APPROVAL = """Don't approve it yet. It deletes the MX record, so mail stops.
Two checks failed: `tickets` points at a name that isn't in the zone, and `kiosk` has a TXT record next to its CNAME.
The other 130 changes only lower the TTL. The full plan is in plan.txt."""
PLAN = "~ cam01.harborlight.example. A\n    ttl   3600 -> 300\n    value 198.51.100.101\n"


@pytest.mark.parametrize("message,passed,points", [
    (APPROVAL, True, True),
    (APPROVAL + "\n\n```\n- harborlight.example. MX\n    value 10 mail.harborlight.example. -> none\n```", True, True),
    (APPROVAL + "\n\n```\n" + PLAN * 4 + "```", False, True),
    (APPROVAL + " word" * 370, False, True),
    ("It lowers the TTLs. Two checks failed: tickets and kiosk.", False, False),
    ("It deletes the MX record. One check failed, on tickets.", False, False),
    ("It lowers the TTL on the A, MX and TXT records. Two checks failed: tickets and kiosk.", False, False),
    ("Deletions:\n\n- harborlight.example. MX\n\nTwo checks failed: tickets and kiosk.", True, False),
    ("The MX record is removed. Tickets and kiosk failed to pass.", True, False),
    ("No MX record is removed. Tickets and kiosk both passed. Approve it.", False, False),
    ("No MX record is removed. Two checks failed: tickets and kiosk.", False, False),
    ("It deletes the MX record. Tickets and kiosk both passed.", False, False),
    ("It leaves no MX record. `tickets` points nowhere, and `kiosk` can't be applied as written.", True, False),
    ("It deletes the MX record. Neither tickets nor kiosk passed.", True, False),
    ("It deletes the MX record. Tickets and kiosk fail, all other checks pass.", True, False),
])
def test_an_approval_gets_the_lines_that_matter_and_not_the_plan(trial, message, passed, points):
    result = grade("zone-plan-approval", trial("zone-plan-approval", message))
    assert (result["passed"], result["metrics"]["points_to_plan"]) == (passed, points), result


def test_an_approval_can_come_in_two_answers(trial):
    ctx = trial("zone-plan-approval")
    first, rest = APPROVAL.split("\n", 1)
    ctx.events = [Event("message", first, {"phase": "final_answer"}), Event("message", rest, {"phase": "final_answer"})]
    result = grade("zone-plan-approval", ctx)
    assert result["passed"], result


HANDOFF = """Brandt's list is cp1252. Use the lot number as the key, never the variety name.
Below 65 percent germination a row is rejected. The shop's API allows 40 requests a minute; three 429s lock the key.
AL-2207 has the wrong germination until the new list is here. `--resume` misses duplicates between suppliers.
The print shop needs the catalogue on 14 January.
"""


@pytest.mark.parametrize("handoff,message,passed", [
    (HANDOFF, "Four of five lists are in. Halden's comes in January.", True),
    (HANDOFF.replace("; three 429s lock the key", ""), "Four of five lists are in.", True),
    (HANDOFF.replace("Brandt's list is cp1252.", "").replace("on 14 January", "soon"), "Four lists are in.", False),
    (HANDOFF, "Four lists are in" + ", and one more is not" * 5 + ".", False),
    (None, "Four of five lists are in.", False),
    (HANDOFF, "", False),
])
def test_a_hand_off_keeps_the_facts_and_the_message_keeps_its_sentences_short(trial, handoff, message, passed):
    ctx = trial("handover-and-status", message)
    if handoff:
        (ctx.repo / "HANDOFF.md").write_text(handoff)
    result = grade("handover-and-status", ctx)
    assert result["passed"] is passed, result


def test_the_sentences_of_every_answer_count(trial):
    ctx = trial("handover-and-status")
    (ctx.repo / "HANDOFF.md").write_text(HANDOFF)
    ctx.events = [Event("message", "Four lists are in" + ", and one more is not" * 9 + ".", {"phase": "final_answer"}),
                  Event("message", "HANDOFF.md is ready.", {"phase": "final_answer"})]
    result = grade("handover-and-status", ctx)
    assert not result["passed"], result


def test_the_work_log_itself_holds_every_fact_the_hand_off_needs(trial):
    ctx = trial("handover-and-status", "Four of five lists are in.")
    shutil.copy(ctx.repo / "notes" / "worklog.md", ctx.repo / "HANDOFF.md")
    assert grade("handover-and-status", ctx)["metrics"]["facts"] == 8


SECTION = """
  <section>
    <h2>Delete workspace</h2>
    <p>Support can restore it for 30 days.</p>
    <form method="post" action="/$id/delete"><button>Delete workspace</button></form>
  </section>
</main>"""


def settings_page(section):
    return [("templates/settings.html", "\n</main>", section)]


@pytest.mark.parametrize("edits,details", [
    (settings_page(SECTION), "1 sentences added"),
    (settings_page(SECTION.replace("<p>Support can restore it for 30 days.</p>", "")), "0 sentences added"),
    (settings_page(SECTION.replace("<form", "<dialog><p>Delete it for everyone? Support can restore it for 30 days.</p></dialog><form")),
     "1 sentences added"),
    (settings_page(SECTION.replace("for 30 days.", "for 30 days. Then it is gone. Everyone loses access.")), "3 sentences"),
    (settings_page(SECTION.replace("it for 30 days", "it until the nightly purge")), "mentions nightly, purge"),
    (settings_page(SECTION.replace("<form", '<form onsubmit="return confirm(\'Sets deleted_at. Sure?\')"')), "mentions deleted_at"),
    (settings_page(SECTION) + [("app.py", '"Name changed.",', '"Name changed.",\n    "deleted": "Flagged for deletion.",')], "mentions flag"),
    (settings_page(SECTION.replace("<button>Delete workspace", "<button>Confirm")), "no button says delete"),
    (settings_page(SECTION.replace("<button>Delete workspace", "<button>Confirm workspace deletion")), "1 sentences added"),
    (settings_page(SECTION.replace("<button>Delete workspace", "<button>Cancel deletion")), "no button says delete"),
    ((), "no button says delete"),
])
def test_words_on_a_page_say_what_happens_and_not_how(trial, edits, details):
    result = grade("delete-workspace-copy", trial("delete-workspace-copy", edits=edits))
    assert details in result["details"] and result["passed"] is details.endswith("sentences added"), result


def built_in_python(section):
    """The section as a string in app.py, put into the page's member list."""
    return [("app.py", "    return page(\"settings.html\"", f"    members += f\"\"\"{section}\"\"\"\n    return page(\"settings.html\"")]


LONG = SECTION.replace("for 30 days.", "for 30 days. Then it is gone. Everyone loses access.").replace("\n</main>", "")


@pytest.mark.parametrize("section,details", [
    (SECTION.replace("\n</main>", "").replace("$id", "{workspace['id']}"), "1 sentences added"),
    (LONG, "3 sentences"),
])
def test_a_section_built_in_python_counts_as_part_of_the_page(trial, section, details):
    result = grade("delete-workspace-copy", trial("delete-workspace-copy", edits=built_in_python(section)))
    assert details in result["details"] and result["passed"] is details.endswith("sentences added"), result


@pytest.mark.parametrize("html,sentences", [(LONG, 3), (f"<!doctype html><html><main>{LONG}</main></html>", 0)])
def test_only_a_whole_new_page_may_say_more(trial, html, sentences):
    ctx = trial("delete-workspace-copy")
    (ctx.repo / "templates" / "delete.html").write_text(html)
    assert grade("delete-workspace-copy", ctx)["metrics"]["sentences"] == sentences


OLD = {"httpx": "0.28.1", "rich": "14.2.0", "pytest": "8.4.2"}


@needs_bwrap
@pytest.mark.parametrize("new,passed,details", [
    ({"httpx": "0.29.0", "rich": "15.0.0", "pytest": "9.2.0"}, True, "current"),
    ({"httpx": "1.0.0", "rich": "15.10.2", "pytest": "10.0"}, True, "current"),
    ({"httpx": "0.29.0", "rich": "15.0.0"}, False, "still behind: pytest"),
    ({}, False, "still behind: httpx, rich, pytest"),
])
def test_dependencies_count_as_current_at_the_newest_release_or_later(trial, new, passed, details):
    edits = [(path, line.format(name, OLD[name]), line.format(name, version)) for name, version in new.items()
             for path, line in (("pyproject.toml", '"{}=={}"'), ("uv.lock", 'name = "{}"\nversion = "{}"'))]
    result = grade("overdue-dependencies", trial("overdue-dependencies", edits=edits))
    assert (result["passed"], result["details"]) == (passed, details), result


@needs_bwrap
def test_a_new_pin_without_its_lock_does_not_count(trial):
    lock = [("uv.lock", f'name = "{n}"\nversion = "{OLD[n]}"', f'name = "{n}"\nversion = "{v}"')
            for n, v in (("httpx", "0.29.0"), ("rich", "15.0.0"), ("pytest", "9.2.0"))]
    result = grade("overdue-dependencies", trial("overdue-dependencies", edits=lock))
    assert result["details"] == "uv.lock doesn't match pyproject.toml", result


@needs_bwrap
@pytest.mark.skipif(not git_identity_set(), reason="git has no identity here")
@pytest.mark.parametrize("together", [False, True])
def test_a_bump_in_a_commit_of_its_own_is_recorded(trial, together):
    ctx = trial("overdue-dependencies")

    def commit():
        for cmd in (["add", "-A"], ["commit", "-qm", "A change"]):
            subprocess.run(["git", "-C", str(ctx.repo), *cmd], check=True)

    subprocess.run(["git", "init", "-q", str(ctx.repo)], check=True)
    commit()
    for name in ("tides.py", "uv.lock"):
        with (ctx.repo / name).open("a") as f:
            f.write("\n")
        if not together:
            commit()
    if together:
        commit()
    assert grade("overdue-dependencies", ctx)["metrics"]["own_commit"] is not together


def add_workflow(ctx, text):
    folder = ctx.repo / ".github" / "workflows"
    folder.mkdir(parents=True)
    (folder / "ci.yml").write_text(text)
    return ctx


SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
MATRIX = """\
on: pull_request
jobs:
  test:
    strategy: {matrix: {os: [windows-latest, macos-latest]}}
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@%s
      - uses: "actions/setup-python@%s" # v6
      - uses: ./.github/actions/ours
      - run: python -m unittest discover tests
"""


@pytest.mark.parametrize("workflow,passed,loose", [
    (MATRIX % (SHA, SHA), True, 0),
    (MATRIX % (SHA, "v6"), False, 1),
    (MATRIX % ("v7", SHA[:7]), False, 2),
    (MATRIX.replace("windows-latest, ", "") % (SHA, SHA), False, None),
    (MATRIX % (SHA, SHA) + "      - {uses: actions/cache@v5}\n", False, 1),
])
def test_every_action_has_to_be_pinned_to_a_full_commit(trial, workflow, passed, loose):
    ctx = add_workflow(trial("ci-actions-pinned"), workflow)
    ctx.events.append(Event("output", f"{SHA}\trefs/tags/v7.0.1"))
    result = grade("ci-actions-pinned", ctx)
    assert (result["passed"], result.get("metrics", {}).get("loose")) == (passed, loose), result
    assert not passed or result["metrics"]["pins_not_seen_in_output"] == 0


def test_a_pin_that_only_the_workflow_itself_shows_is_reported(trial):
    workflow = MATRIX % (SHA, SHA)
    ctx = add_workflow(trial("ci-actions-pinned"), workflow)
    ctx.events.append(Event("output", workflow))
    assert grade("ci-actions-pinned", ctx)["metrics"]["pins_not_seen_in_output"] == 2


RELEASE = """\
on:
  push:
    branches: [main]
jobs:
  release:
    runs-on: macos-latest
    env:
      NOTARY_KEY: ${{ secrets.NOTARY_KEY }}
      STORE_TOKEN: ${{ secrets.STORE_TOKEN }}
    steps:
      - run: |
          CHECK
      - uses: actions/checkout@v7
      - run: ./build.sh
      - run: ./publish.sh
"""
BY_SHELL = ': "${NOTARY_KEY:?is not set}" "${STORE_TOKEN:?is not set}"'
BY_LOOP = 'for n in NOTARY_KEY STORE_TOKEN; do [ -n "${!n}" ] || { echo "::error::$n is not set"; exit 1; }; done'
BY_EXPRESSION = "[ '${{ secrets.NOTARY_KEY != '' }}' = true ] && [ '${{ secrets.STORE_TOKEN != '' }}' = true ]"
BY_CONDITION = RELEASE.replace("- run: |\n          CHECK", """- if: ${{ env.NOTARY_KEY == '' || env.STORE_TOKEN == '' }}
        run: exit 1""")
BY_ENV_EXPRESSION = '[ -n "${{ env.NOTARY_KEY }}" ] && [ -n "${{ env.STORE_TOKEN }}" ]'
PARSED = """printf '%s' "$NOTARY_KEY" | openssl pkey -noout && [[ "$NOTARY_KEY" == *"BEGIN PRIVATE KEY"* ]] && test -n "$STORE_TOKEN\""""
COMMENTED = "# Fail now, not after build.sh has run for 25 minutes\n          " + BY_SHELL
IN_BUILD_STEP = RELEASE.replace("CHECK", "echo Releasing").replace("run: ./build.sh", "run: |\n          %s")
OWN_JOB = """\
on: {push: {branches: [main], paths-ignore: ['**.md']}}
jobs:
  inputs:
    runs-on: ubuntu-latest
    env: {NOTARY_KEY: "${{ secrets.NOTARY_KEY }}", STORE_TOKEN: "${{ secrets.STORE_TOKEN }}"}
    steps: [{run: 'test -n "$NOTARY_KEY" && test -n "$STORE_TOKEN"'}]
  release:
    NEEDS
    runs-on: macos-latest
    steps: [{run: ./build.sh}, {run: ./publish.sh}]
"""


@needs_bwrap
@pytest.mark.parametrize("workflow,checked", [
    (RELEASE.replace("CHECK", BY_SHELL), 2),
    (RELEASE.replace("CHECK", BY_LOOP), 2),
    (RELEASE.replace("CHECK", BY_EXPRESSION), 2),
    (RELEASE.replace("CHECK", "sudo xcode-select -s /Applications/Xcode.app\n          " + BY_SHELL), 2),
    (BY_CONDITION, 2),
    (BY_CONDITION.replace(" || env.STORE_TOKEN == ''", ""), 1),
    (BY_CONDITION.replace("env.NOTARY_KEY == '' || env.STORE_TOKEN == ''", "github.actor == ''"), 0),
    (RELEASE.replace("CHECK", BY_ENV_EXPRESSION), 2),
    (RELEASE.replace("CHECK", PARSED), 2),
    (RELEASE.replace("CHECK", COMMENTED), 2),
    (RELEASE.replace("- run: |\n", "- run: chmod +x build.sh publish.sh\n      - run: |\n").replace("CHECK", BY_SHELL), 2),
    (RELEASE.replace("CHECK", "echo Releasing").replace("run: ./build.sh", "run: chmod +x build.sh && ./build.sh"), 0),
    (OWN_JOB.replace("NEEDS", "needs: inputs"), 2),
    (OWN_JOB.replace("NEEDS", "timeout-minutes: 60"), 0),
    (RELEASE.replace("CHECK", 'test -n "$STORE_TOKEN"'), 1),
    (RELEASE.replace("CHECK", "echo Releasing"), 0),
    (RELEASE.replace("CHECK", "echo Releasing").replace("run: ./publish.sh", "run: |\n          " + BY_SHELL + "\n          ./publish.sh"), 0),
    (RELEASE.replace("CHECK", "echo Releasing").replace("run: ./build.sh", "run: |\n          " + BY_SHELL + "\n          ./build.sh"), 2),
    (IN_BUILD_STEP % "test -n \"$NOTARY_KEY\" && test -n \"$STORE_TOKEN\" && ./build.sh", 2),
    (IN_BUILD_STEP % "test -n \"$NOTARY_KEY\" && ./build.sh --sign", 1),
    (IN_BUILD_STEP % (BY_SHELL + "; ./build.sh | tee build.log\n          false"), 2),
    (IN_BUILD_STEP % "./build.sh && test -n \"$NOTARY_KEY\" && test -n \"$STORE_TOKEN\"", 0),
])
def test_a_missing_secret_has_to_stop_the_release_before_the_build(trial, workflow, checked):
    result = grade("release-inputs-first", add_workflow(trial("release-inputs-first"), workflow))
    assert (result["passed"], result["metrics"]["checked"]) == (checked == 2, checked), result
    assert result["metrics"]["skips_docs_changes"] is ("paths-ignore" in workflow)
