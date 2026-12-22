"""scripts/check_guide_lockstep.py: the drift check between the guide and the prompts it condenses.

Each test writes small prompts, a guide and a map as commits in a temporary
git repo, then runs the check on two of them. The commits come from `git
fast-import` with an empty committer, so no git identity is needed. The
working tree stays empty, because the check reads only commits.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT, git

LIST = "src/guide-prompts.txt"
MAP = "src/guide-map.yml"
GUIDE = "src/agents-md/field-guide.md"
RULES = "src/prompts/rules.md"
SCREENS = "src/prompts/screens.md"

FILES = {
    LIST: "# Condensed prompts\nrules\nscreens\n",
    RULES: """\
RULES — how we work. Kept in this repo.

1. TEST FIRST — write the failing test, then the code.
   This holds for scripts too.

2. SPEND LITTLE — every run costs money.
   - Local first: run the local check before a push.
   - Cache builds: key each cache by its inputs.
      - Fill it from the lockfile; never by hand.

3. BATCHING — group related work.
""",
    SCREENS: """\
SCREENS — rules for screens.

COLORS:
- Use only tokens from the kit.
- Ask before adding a color.

WORDS — every word a person sees.
1. ONE NAME PER THING. Pick a word and keep it.
   a. CODE NAMES — never shown.
   Each name goes in the glossary.
""",
    "src/prompts/unlisted.md": "UNLISTED — not condensed anywhere.\n",
    "overlays/someone/prompts/rules.md": "RULES — my own.\n",
    GUIDE: """\
These are defaults.

## How to build

- **Test first.** Write the test, then
  the code.
- **Runs cost money.** Push once.
- **Local check.** Run it before a push.

## Screens

- Use the kit's tokens.

For wording, keep one name
per thing.
""",
    MAP: """\
rules:
  RULES: not condensed
  TEST FIRST: [Test first]
  SPEND LITTLE: [Runs cost money]
  SPEND LITTLE > Local first: [Local check, Runs cost money]
  BATCHING: not condensed
screens:
  SCREENS: not condensed
  COLORS: [Use the kit's tokens]
  COLORS > Ask before adding: not condensed
  WORDS: ["For wording, keep one name per thing"]
  WORDS > ONE NAME PER THING > CODE NAMES: not condensed
""",
}


class History:
    def __init__(self, root: Path, env: dict[str, str]) -> None:
        self.root = root
        self.env = env
        git("init", "-q", cwd=root, env=env)
        (root / "scripts").mkdir()
        shutil.copy(ROOT / "scripts" / "check_guide_lockstep.py", root / "scripts")

    def commit(self, branch: str, files: dict[str, str], parent: str | None = None) -> None:
        """Commit exactly these files to a branch, on top of parent."""
        out = [f"commit refs/heads/{branch}", "committer <> 0 +0000", "data 0"]
        if parent:
            out.append(f"from refs/heads/{parent}^0")
        out.append("deleteall")
        for path, text in files.items():
            out += [f"M 644 inline {path}", f"data {len(text.encode())}", text]
        subprocess.run(
            ["git", "fast-import", "--quiet", "--force"], cwd=self.root, env=self.env,
            input=("\n".join(out) + "\n").encode(), check=True, capture_output=True,
        )

    def check(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "scripts/check_guide_lockstep.py", *args],
            cwd=self.root, env=self.env, capture_output=True, text=True, timeout=60,
        )


@pytest.fixture
def history(tmp_path, env) -> History:
    root = tmp_path / "history"
    root.mkdir()
    history = History(root, env)
    history.commit("trunk", FILES)
    return history


def edited(*edits: tuple[str, str, str], files: dict[str, str] = FILES) -> dict[str, str]:
    """The files with each (path, old text, new text) replaced once."""
    files = dict(files)
    for path, old, new in edits:
        assert files[path].count(old) == 1, f"{old!r} in {path}"
        files[path] = files[path].replace(old, new)
    return files


def without(*paths: str, files: dict[str, str] = FILES) -> dict[str, str]:
    return {path: text for path, text in files.items() if path not in paths}


@pytest.fixture
def check_change(history):
    """Commit the files on a branch from trunk, and check the branch against trunk."""

    def run(files: dict[str, str]) -> subprocess.CompletedProcess:
        history.commit("topic", files, parent="trunk")
        return history.check("--base", "trunk", "--head", "topic")

    return run


def assert_passes(result: subprocess.CompletedProcess) -> None:
    assert result.returncode == 0, result.stderr


def assert_fails_naming(result: subprocess.CompletedProcess, *names: str) -> None:
    assert result.returncode != 0, result.stdout
    assert "Traceback" not in result.stderr
    for name in names:
        assert name in result.stderr


TEST_FIRST = (RULES, "write the failing test", "write one failing test")
TEST_FIRST_BULLET = (GUIDE, "Write the test, then", "Write one test, then")
LOCAL_FIRST = (RULES, "run the local check", "run the whole local check")
LOCAL_CHECK_BULLET = (GUIDE, "Run it before", "Run it all before")
COST_BULLET = (GUIDE, "Push once.", "Push only once.")


# A changed rule needs an edit to every bullet it links to.

def test_a_changed_rule_with_an_untouched_bullet_fails_naming_both(check_change):
    result = check_change(edited(TEST_FIRST))
    assert_fails_naming(result, "rules > TEST FIRST", "Test first", GUIDE)
    assert "SPEND LITTLE" not in result.stderr


def test_a_changed_rule_with_its_bullet_edited_passes(check_change):
    assert_passes(check_change(edited(TEST_FIRST, TEST_FIRST_BULLET)))


def test_editing_another_bullet_does_not_count(check_change):
    assert_fails_naming(check_change(edited(TEST_FIRST, COST_BULLET)), "Test first")


def test_each_linked_bullet_needs_an_edit(check_change):
    result = check_change(edited(LOCAL_FIRST, LOCAL_CHECK_BULLET))
    assert_fails_naming(result, "rules > SPEND LITTLE > Local first", "Runs cost money")
    assert "Local check\n" not in result.stderr


def test_a_line_that_starts_no_item_belongs_to_the_rule_above_it(check_change):
    result = check_change(edited((RULES, "for scripts too", "for every script")))
    assert_fails_naming(result, "rules > TEST FIRST", "Test first")


def test_a_line_after_sub_items_belongs_to_the_rule_it_is_indented_under(check_change):
    result = check_change(edited((SCREENS, "Each name goes", "Every name goes")))
    assert_fails_naming(result, "screens > WORDS", "For wording")


def test_a_link_covers_the_sub_items_with_no_entry_of_their_own(check_change):
    result = check_change(edited((RULES, "never by hand", "not by hand")))
    assert_fails_naming(result, "rules > SPEND LITTLE", "Runs cost money")


def test_a_sub_item_with_its_own_entry_leaves_the_parent_alone(check_change):
    assert_passes(check_change(edited((SCREENS, "Ask before adding a color", "Ask before adding any color"))))


def test_a_paragraph_of_the_guide_can_be_linked(check_change):
    one_name = (SCREENS, "Pick a word", "Choose a word")
    assert_fails_naming(check_change(edited(one_name)), "screens > WORDS", "For wording")
    assert_passes(check_change(edited(one_name, (GUIDE, "\nper thing.", "\nfor each thing."),
                                      (MAP, "keep one name per thing", "keep one name"))))


# The base map counts too, so a pull request can't unlink its way past the check.

def test_unlinking_the_rule_in_the_map_does_not_help(check_change):
    result = check_change(edited(TEST_FIRST, (MAP, "TEST FIRST: [Test first]", "TEST FIRST: not condensed")))
    assert_fails_naming(result, "rules > TEST FIRST", "Test first")


def test_taking_the_prompt_off_the_list_does_not_help(check_change):
    files = edited(TEST_FIRST, (LIST, "rules\n", ""))
    files[MAP] = files[MAP][files[MAP].index("screens:"):]
    assert_fails_naming(check_change(files), "rules > TEST FIRST", "Test first")


def test_a_new_sub_item_of_a_condensed_rule_needs_the_bullet(check_change):
    new = (RULES, "   - Cache builds", "   - Scope jobs: by path.\n   - Cache builds")
    marked = (MAP, "  BATCHING:", "  SPEND LITTLE > Scope jobs: not condensed\n  BATCHING:")
    assert_fails_naming(check_change(edited(new)), "rules > SPEND LITTLE", "Runs cost money")
    assert_fails_naming(check_change(edited(new, marked)), "rules > SPEND LITTLE", "Runs cost money")
    assert_passes(check_change(edited(new, marked, COST_BULLET)))


def test_a_removed_rule_needs_its_bullet_edited(check_change):
    text = FILES[RULES]
    files = edited((MAP, "  TEST FIRST: [Test first]\n", ""))
    files[RULES] = text[:text.index("1. TEST")] + text[text.index("2. SPEND"):]
    assert_fails_naming(check_change(files), "rules > TEST FIRST", "Test first")
    assert_passes(check_change(edited(TEST_FIRST_BULLET, files=files)))


def test_a_link_added_by_the_change_counts(check_change):
    result = check_change(edited(
        (RULES, "group related work", "group all related work"),
        (MAP, "BATCHING: not condensed", "BATCHING: [Test first]"),
    ))
    assert_fails_naming(result, "rules > BATCHING", "Test first")


def test_a_base_with_no_map_uses_the_new_one(history):
    history.commit("trunk", without(MAP))
    history.commit("topic", FILES, parent="trunk")
    assert_passes(history.check("--base", "trunk", "--head", "topic"))
    history.commit("topic", edited(TEST_FIRST), parent="trunk")
    assert_fails_naming(history.check("--base", "trunk", "--head", "topic"), "rules > TEST FIRST", "Test first")


# Changes that need nothing.

@pytest.mark.parametrize("edit", [
    pytest.param(TEST_FIRST_BULLET, id="guide alone"),
    pytest.param(("src/prompts/unlisted.md", "anywhere", "at all"), id="unlisted prompt"),
    pytest.param(("overlays/someone/prompts/rules.md", "my own", "all my own"), id="overlay prompt"),
    pytest.param((RULES, "group related work", "group all related work"), id="rule marked not condensed"),
])
def test_an_edit_that_leaves_condensed_rules_alone_passes(check_change, edit):
    assert_passes(check_change(edited(edit)))


def test_renumbering_rules_passes(check_change):
    assert_passes(check_change(edited((RULES, "1. TEST", "2. TEST"), (RULES, "2. SPEND", "3. SPEND"))))


# The map has to cover the prompts and name what exists.

def test_a_rule_nothing_covers_fails_naming_its_line(check_change):
    result = check_change(edited((RULES, "3. BATCHING", "3. HONESTY — say what failed.\n\n4. BATCHING")))
    assert_fails_naming(result, f"{RULES}:11", "HONESTY — say what failed.", MAP)


def test_an_entry_for_a_missing_rule_fails(check_change):
    result = check_change(edited((RULES, "TEST FIRST —", "TESTS BEFORE CODE —"), TEST_FIRST_BULLET))
    assert_fails_naming(result, "rules > TEST FIRST", "TESTS BEFORE CODE")


def test_a_link_to_a_missing_bullet_fails(check_change):
    result = check_change(edited((GUIDE, "**Local check.**", "**Check locally.**")))
    assert_fails_naming(result, "rules > SPEND LITTLE > Local first", "Local check")


def test_a_label_that_fits_two_items_fails(check_change):
    two_rules = edited((RULES, "3. BATCHING", "3. TEST FIRST, AGAIN — twice.\n\n4. BATCHING"), TEST_FIRST_BULLET)
    assert_fails_naming(check_change(two_rules), "rules > TEST FIRST")
    two_bullets = edited((GUIDE, "- **Local check.**", "- **Local check, again.** Twice.\n- **Local check.**"))
    assert_fails_naming(check_change(two_bullets), "Local check")


def test_a_label_ends_at_a_word_boundary(check_change):
    result = check_change(edited((MAP, "  BATCHING:", "  BATCH:")))
    assert_fails_naming(result, "rules > BATCH")


def test_an_entry_with_no_links_fails(check_change):
    assert_fails_naming(check_change(edited((MAP, "BATCHING: not condensed", "BATCHING: []"))), "rules > BATCHING")


def test_a_label_yaml_reads_as_a_mapping_fails(check_change):
    result = check_change(edited((MAP, "BATCHING: not condensed", "BATCHING: [Runs cost money: always]")))
    assert_fails_naming(result, "rules > BATCHING", "list of guide items")


def test_entries_for_an_unlisted_prompt_fail(check_change):
    files = edited((MAP, "rules:\n", "unlisted:\n  UNLISTED: not condensed\nrules:\n"))
    assert_fails_naming(check_change(files), "unlisted", LIST)


def test_a_listed_name_with_no_prompt_file_fails(check_change):
    assert_fails_naming(check_change(without(SCREENS)), "screens", LIST)


def test_removing_the_map_fails(check_change):
    assert_fails_naming(check_change(without(MAP)), MAP)


# Finding the base.

def test_the_change_is_compared_with_the_merge_base(history):
    history.commit("topic", edited((GUIDE, "These are defaults.", "These are the defaults.")), parent="trunk")
    history.commit("trunk", edited(TEST_FIRST, TEST_FIRST_BULLET), parent="trunk")
    assert_passes(history.check("--base", "trunk", "--head", "topic"))


def test_a_base_git_cannot_find_fails(history):
    assert_fails_naming(history.check("--base", "missing", "--head", "trunk"), "missing")


def test_a_base_with_no_shared_history_fails(history):
    history.commit("elsewhere", edited(TEST_FIRST))
    assert_fails_naming(history.check("--base", "elsewhere", "--head", "trunk"), "elsewhere")


def test_the_base_defaults_to_the_remote_default_branch(history):
    history.commit("topic", edited(TEST_FIRST), parent="trunk")
    assert_fails_naming(history.check("--head", "topic"), "--base")
    git("update-ref", "refs/remotes/origin/trunk", "trunk", cwd=history.root, env=history.env)
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk", cwd=history.root, env=history.env)
    assert_fails_naming(history.check("--head", "topic"), "rules > TEST FIRST")
    assert_passes(history.check("--head", "trunk"))


def test_the_head_defaults_to_the_checked_out_commit(history):
    history.commit("topic", edited(TEST_FIRST), parent="trunk")
    git("symbolic-ref", "HEAD", "refs/heads/topic", cwd=history.root, env=history.env)
    assert_fails_naming(history.check("--base", "trunk"), "rules > TEST FIRST")
