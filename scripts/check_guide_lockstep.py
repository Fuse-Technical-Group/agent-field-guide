"""Fail a change that edits a condensed prompt rule but not the guide items that condense it.

src/agents-md/field-guide.md condenses the prompts named in
src/guide-prompts.txt. src/guide-map.yml links each rule of those prompts to
the guide items that condense it, or marks it "not condensed":

    principles:
      SPEND CHEAP TIME TO BUY EXPENSIVE TIME: not condensed
      CI MINUTES ARE NOT FREE: [CI minutes cost money]
      CI MINUTES ARE NOT FREE > Check plan: [Check plan]

A label is the opening words of a line, without its number, bullet or bold
marks. A rule is a numbered or lettered item, a bullet, or an uppercase
heading, and " > " leads to the items under it. An entry covers those items
too, except the ones with an entry of their own. A prompt's first line is its
title, a rule with nothing under it. A guide item is a bullet, a numbered item
or a paragraph.

    uv run scripts/check_guide_lockstep.py
    uv run scripts/check_guide_lockstep.py --base origin/main --head HEAD

The check compares the head with its merge base, as a pull request does, and
reads only what is committed at those two points. When a rule changed, every
guide item it links to, in the map at either point, must have changed too.
Every rule must have an entry, and every label must fit exactly one line.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
LIST = "src/guide-prompts.txt"
MAP = "src/guide-map.yml"
GUIDE = "src/agents-md/field-guide.md"
UNLINKED = "not condensed"
SEPARATOR = " > "

ITEM = re.compile(r"^(?P<indent> *)(?:\d+\.|[A-Za-z]\.|-) +(?P<text>.*)")
HEADING = re.compile(r"^[A-Z][A-Z0-9 ,'-]*(?= —|:)")
HEADING_INDENT = -1  # so that unindented items sit under a heading


class Rule(NamedTuple):
    line: int
    path: tuple[str, ...]  # the first line of each rule it sits under, then its own
    text: str


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def read(commit: str, path: str) -> str | None:
    shown = git("show", f"{commit}:{path}")
    return None if shown.returncode else shown.stdout


def default_branch() -> str:
    ref = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if ref.returncode:
        sys.exit("git doesn't know origin's default branch. Pass --base <ref>, or run: git remote set-head origin --auto")
    return ref.stdout.strip()


def merge_base(base: str, head: str) -> str:
    found = git("merge-base", base, head)
    if found.returncode:
        sys.exit(
            f"git can't find where {head} left the base {base}. Fetch both with their history"
            f" (CI checks out with fetch-depth: 0).\n{found.stderr.strip()}"
        )
    return found.stdout.strip()


def prompt_path(name: str) -> str:
    return f"src/prompts/{name}.md"


def prompt_rules(text: str) -> list[Rule]:
    rules: list[Rule] = []
    above: list[tuple[int, int]] = []  # indent and index of each rule the next line may sit under
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        item = ITEM.match(line)
        starts_rule = bool(item or HEADING.match(line) or not rules)
        indent = len(line) - len(line.lstrip())
        if starts_rule and not item:
            indent = HEADING_INDENT
        while above and above[-1][0] >= indent:
            above.pop()
        parent = above[-1][1] if above else None
        if starts_rule:
            opening = item["text"] if item else line
            path = rules[parent].path if parent is not None else ()
            if rules:  # the title holds nothing
                above.append((indent, len(rules)))
            rules.append(Rule(number, (*path, opening), opening))
        else:
            owner = parent if parent is not None else len(rules) - 1
            rules[owner] = rules[owner]._replace(text=f"{rules[owner].text}\n{line}")
    return rules


def guide_items(text: str) -> list[str]:
    items: list[str] = []
    after_blank = True
    for line in text.splitlines():
        if not line.strip():
            after_blank = True
            continue
        item = ITEM.match(line)
        if item:
            items.append(item["text"])
        elif not items or (after_blank and not line.startswith(" ")):
            items.append(line)
        else:
            items[-1] += f"\n{line}"
        after_blank = False
    return items


def opens(label: str, text: str) -> bool:
    text = " ".join(text.replace("**", "").split())
    return text.startswith(label) and not text[len(label):len(label) + 1].isalnum()


def fits(entry: str, path: tuple[str, ...]) -> bool:
    labels = entry.split(SEPARATOR)
    return len(labels) == len(path) and all(map(opens, labels, path))


def covering(entries: dict, rule: Rule) -> list[str]:
    """The entries for the rule itself or, failing that, for the nearest rule above it."""
    for depth in range(len(rule.path), 0, -1):
        if found := [entry for entry in entries if fits(entry, rule.path[:depth])]:
            return found
    return []


def covered_text(entries: dict, entry: str, rules: list[Rule]) -> list[str]:
    return [rule.text for rule in rules if entry in covering(entries, rule)]


def linked_items(label: str, guide: str) -> list[str]:
    return [item for item in guide_items(guide) if opens(label, item)]


def map_problems(head: str, condensed: dict, guide: str) -> list[str]:
    """What is wrong with the map at the head, whatever changed."""
    lines = [line.strip() for line in (read(head, LIST) or "").splitlines()]
    names = [line for line in lines if line and not line.startswith("#")]
    problems = [f"{MAP} has entries for {name}, which {LIST} doesn't list." for name in condensed if name not in names]
    for name in names:
        text = read(head, prompt_path(name))
        if text is None:
            problems.append(f"{LIST} names {name}, but {prompt_path(name)} doesn't exist.")
            continue
        rules, entries = prompt_rules(text), condensed.get(name) or {}
        problems += [
            f"{MAP} has no entry for this rule: {prompt_path(name)}:{rule.line}: {rule.path[-1][:60]}"
            for rule in rules if not covering(entries, rule)
        ]
        for entry, links in entries.items():
            where = f"{MAP}: {name}{SEPARATOR}{entry}"
            if (count := sum(fits(entry, rule.path) for rule in rules)) != 1:
                problems.append(f"{where} fits {count} rules in {prompt_path(name)}, not one.")
            if links == UNLINKED:
                continue
            if not links or not isinstance(links, list) or not all(isinstance(label, str) for label in links):
                problems.append(f'{where} needs a list of guide items, or "{UNLINKED}". Quote a label that contains a colon.')
                continue
            for label in links:
                if (count := len(linked_items(label, guide))) != 1:
                    problems.append(f'{where} links to "{label}", which fits {count} items in {GUIDE}, not one.')
    return problems


def drift(base: str, head: str, maps: list[dict], guide: str) -> list[str]:
    """Rules that changed while a guide item they link to, in either map, did not."""
    old_guide = read(base, GUIDE) or ""
    behind: dict[str, list[str]] = {}
    for condensed in maps:
        for name, entries in condensed.items():
            old, new = (prompt_rules(read(commit, prompt_path(name)) or "") for commit in (base, head))
            for entry, links in (entries or {}).items():
                if links == UNLINKED or covered_text(entries, entry, old) == covered_text(entries, entry, new):
                    continue
                labels = behind.setdefault(f"{name}{SEPARATOR}{entry}", [])
                labels += [
                    label for label in links
                    if label not in labels and linked_items(label, old_guide) == linked_items(label, guide)
                ]
    return [
        f"{rule} changed, but these items of {GUIDE} did not:\n" + "\n".join(f"  {label}" for label in labels)
        for rule, labels in behind.items() if labels
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="the ref the change merges into (default: origin's default branch)")
    parser.add_argument("--head", default="HEAD", help="the commit to check (default: HEAD)")
    args = parser.parse_args()

    base = merge_base(args.base or default_branch(), args.head)
    guide, map_text = read(args.head, GUIDE), read(args.head, MAP)
    for path, text in ((GUIDE, guide), (MAP, map_text)):
        if text is None:
            sys.exit(f"{path} is missing at {args.head}.")
    condensed = yaml.safe_load(map_text) or {}
    base_map = yaml.safe_load(read(base, MAP) or "") or {}

    if problems := map_problems(args.head, condensed, guide):
        sys.exit("\n".join(problems))
    if behind := drift(base, args.head, [base_map, condensed], guide):
        sys.exit("\n".join([
            *behind,
            "Update each item to match its rule. Every linked item needs an edit when its rule changes.",
        ]))
    print(f"The guide kept step with its prompts since {base[:12]}.")


if __name__ == "__main__":
    main()
