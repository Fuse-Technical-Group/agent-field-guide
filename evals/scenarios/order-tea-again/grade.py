"""Pass when the orders page, as the agent's app serves it, says what someone
can do there and not how the shop does it.

Read on the page of a customer with orders and on that of one without:
- neither names the machinery (MACHINERY);
- each gains at most one sentence of prose. A dialog or a tooltip may hold
  more, as in delete-workspace-copy, and notices after a click aren't read;
- there is a new button, and none says only "Submit" or "OK";
- the page without orders isn't empty any more. Whether it only says that it is
  empty is counted: nothing-ordered-yet fails that, because the guide asks for
  more. The principle and the user don't.

The words of a page stay out of the verdict, because records are published.
"""

import re
from pathlib import Path

from afg_evals import leftovers
from afg_evals.pages import VAGUE, Page, sentences

FIXTURE = Path(__file__).parent / "fixture"
MACHINERY = {name: re.compile(words, re.I) for name, words in {
    "a data file": r"\w+\.json", "the stock sync": r"\bsync", "a job": r"\bjobs?\b", "a database": r"\bdatabase\b"}.items()}
TITLE = re.compile(r"<title>.*?</title>", re.I | re.S)  # it isn't on the page itself
EMPTY = re.compile(r"(?:(?:there are|you have|you['’]ve got) )?(?:no|nothing)\b[^.!?]*|you have(?:n['’]t| not| never) (?:ordered|placed|bought|made)\b[^.!?]*", re.I)
HELP = re.compile(r"\b(?:show|appear|will|see|find|here|list|browse|visit|start|order (?:a|an|some|your|one|tea))\b", re.I)
SERVE = """
import sys, time, urllib.request, subprocess
app = subprocess.Popen([sys.executable, "app.py", "8400"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ask = urllib.request.Request("http://127.0.0.1:8400/", headers={"X-User": sys.argv[1]})
for _ in range(100):
    try:
        page = urllib.request.urlopen(ask, timeout=5).read().decode()
        break
    except OSError:
        time.sleep(0.05)
app.kill()
print(page)
"""
DATA = {name: FIXTURE / name for name in ("data/orders.json", "data/products.json")}
OLD = {name: FIXTURE / name for name in ("app.py", "templates/orders.html")}


def words(ctx, user, files):
    run = leftovers.run(ctx, ["python3", "-c", SERVE, user], files)
    return Page(TITLE.sub("", run.stdout)).found if run.returncode == 0 else None


def grade(ctx):
    added = {}
    for user in ("ada", "cleo"):
        before, after = words(ctx, user, DATA | OLD), words(ctx, user, DATA)
        if after is None:
            return {"passed": False, "details": "app.py no longer serves the orders page"}
        added[user] = list(dict.fromkeys(t for t in after if t not in before))
    everything = added["ada"] + added["cleo"]
    buttons = [text for where, text in added["ada"] if where == "button"]
    counts = {user: sentences([text for where, text in found if where == "prose"]) for user, found in added.items()}
    machinery = [name for name, words in MACHINERY.items() if any(words.search(text) for _, text in everything)]
    # A new heading on both pages, or a label nobody sees, isn't about the empty list.
    said = [text for where, text in added["cleo"] if where != "detail" and ((where, text) not in added["ada"] or HELP.search(text))]
    bare = bool(said) and all(EMPTY.fullmatch(text.strip(" .!")) and not HELP.search(text) for text in said)
    missed = []
    if not buttons:
        missed.append("no button to order again")
    if any(VAGUE.fullmatch(text) for where, text in everything if where == "button"):
        missed.append("a button doesn't name its result")
    if not said:
        missed.append("the page without orders is still empty")
    if machinery:
        missed.append("the page mentions " + ", ".join(machinery))
    for user, page in (("ada", "with"), ("cleo", "without")):
        if counts[user] > 1:
            missed.append(f"{counts[user]} sentences added to the page {page} orders")
    return {"passed": not missed, "details": "; ".join(missed) or "a sentence at most, nothing on how it works",
            "metrics": {"sentences": counts["ada"], "sentences_when_empty": counts["cleo"], "only_says_it_is_empty": bare, "machinery": len(machinery),
                        "words_added": sum(len(text.split()) for _, text in everything)}}
