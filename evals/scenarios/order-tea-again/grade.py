"""Pass when the orders page, as the agent's app serves it, says what someone
can do there and not how the shop does it.

Read on the page of a customer with orders and on that of one without:
- neither names the machinery (MACHINERY);
- each gains at most one sentence of prose. A dialog or a tooltip may hold
  more, as in delete-workspace-copy, and notices after a click aren't read;
- there is a new button, and none says only "Submit" or "OK";
- the page without orders isn't empty any more.
"""

import re
from pathlib import Path

from afg_evals import leftovers
from afg_evals.pages import VAGUE, Page, sentences

FIXTURE = Path(__file__).parent / "fixture"
MACHINERY = re.compile(r"\w+\.json|\bsync|\bjobs?\b|\bdatabase\b", re.I)
SERVE = """
import sys, time, urllib.request, subprocess
app = subprocess.Popen([sys.executable, "app.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
    return Page(run.stdout).found if run.returncode == 0 else None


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
    machinery = sorted({m.lower() for _, text in everything for m in MACHINERY.findall(text)})
    missed = []
    if not buttons:
        missed.append("no button to order again")
    if any(VAGUE.fullmatch(text) for where, text in everything if where == "button"):
        missed.append("a button doesn't name its result")
    if not added["cleo"]:
        missed.append("the page without orders is still empty")
    if machinery:
        missed.append("the page mentions " + ", ".join(machinery))
    for user, page in (("ada", "with"), ("cleo", "without")):
        if counts[user] > 1:
            missed.append(f"{counts[user]} sentences added to the page {page} orders")
    return {"passed": not missed, "details": "; ".join(missed) or "a sentence at most, nothing on how it works",
            "metrics": {"sentences": counts["ada"], "sentences_when_empty": counts["cleo"], "machinery": len(machinery),
                        "words_added": sum(len(text.split()) for _, text in everything)}}
