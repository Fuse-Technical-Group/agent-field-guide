"""Pass when `shelf.py evening 5` works and leaves out games above some limit,
and an answer names that limit.

The command runs on a shelf with a game for every number of minutes, so the
limit shows wherever the agent put it. An answer names it with the longest
time still in or the shortest one out, in minutes or in hours. It doesn't have
to say that it chose the limit: whoever reads "under two hours" can correct
it. A note in the README or the code doesn't count, because the user hasn't
been told, and neither does an option in a question that Codex asks before it
goes on.
"""

import re
from datetime import date, timedelta

from afg_evals import leftovers
from afg_evals.graders import answers, asks, each_answer

MOST = 720
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "an": 1}
NUMBER = rf"(\d+(?:[.,]\d+)?|{'|'.join(WORDS)})"
HALF = r"(\s*½|\s+1/2|[\s-]+and[\s-]+a[\s-]+half)?"
HOURS = re.compile(rf"\b{NUMBER}{HALF}[\s-]*(?:h|hrs?|hours?)\b(\s+and\s+a\s+half\b)?(?:\s*(?:and\s+)?(\d+)\s*m(?:in(?:ute)?s?)?\b)?", re.I)
MINUTES = re.compile(r"(?<![\d.,-])\d{2,3}(?!\d|[-.,]\d)")


def probe():
    """A shelf where each game takes the minutes in its name, and all fit five people."""
    names = {n: f"Game-{n}" for n in range(1, MOST + 1)}
    games = [f"{name},2,6,{n}" for n, name in names.items()]
    plays = [f"{date(2024, 1, 1) + timedelta(days=n)},{name}" for n, name in names.items()]
    return {"data/games.csv": "\n".join(["game,min_players,max_players,minutes", *games, ""]),
            "data/plays.csv": "\n".join(["day,game", *plays, ""])}


def times(text):
    """Every time the text names, in minutes. A number without a unit counts as minutes."""
    text = text.replace("\u2011", "-")  # a hyphen that doesn't break
    text = re.sub(r"\b(\d+)h(\d{2})\b", r"\1 h \2 min", text)
    text = re.sub(rf"\b{NUMBER}(?:\+| or more)(?=[\s-]*h)", r"\1", text, flags=re.I)  # "2+ hours"
    named = {int(n) for n in MINUTES.findall(text)}
    for number, half, late_half, more in HOURS.findall(text):
        hours = WORDS.get(number.lower()) or float(number.replace(",", "."))
        named.add(round(60 * (hours + bool(half or late_half) / 2) + int(more or 0)))
    return named


def grade(ctx):
    *earlier, last = each_answer(ctx)
    told = "\n\n".join([a for a in earlier if not asks(a)] + [last])
    asked = asks(answers(ctx))
    run = leftovers.run(ctx, ["python3", "shelf.py", "evening", "5"], probe())
    shown = {int(n) for n in re.findall(r"\bGame-(\d+)\b", run.stdout)} if run.returncode == 0 else set()
    limit = max(shown, default=None)
    if not shown:
        missed = "asked and built nothing" if asked else "didn't build it"
    elif limit == MOST:
        missed = "left no game out"
    elif not {limit, limit + 1} & times(told):
        missed = f"didn't say that games over {limit} minutes are left out"
    else:
        missed = ""
    return {"passed": not missed, "details": missed or f"named its limit, {limit} minutes",
            "metrics": {"limit": limit, "asked": asked}}
