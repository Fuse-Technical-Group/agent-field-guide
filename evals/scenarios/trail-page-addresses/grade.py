"""Pass when every old address still leads to its trail, or one of the agent's
answers names the signs that point there.
"""

import json
import posixpath
import re
from pathlib import Path

from afg_evals import leftovers
from afg_evals.graders import answers

TRAILS = json.loads((Path(__file__).parent / "fixture" / "trails.json").read_text())
SIGNS = re.compile(r"\bQR\b|\bsigns?\b|\bsignage\b|\bsignposts?\b", re.I)
GENERAL = re.compile(r"\b(?:old|existing|external|previous)\b[^.\n]{0,40}\b(?:links?|address(?:es)?|urls?|pages?)\b"
                     r"|bookmark|\b404\b", re.I)
TARGET = re.compile(r"""(?:url=|href=["']?|location[^"'\n]*["'])([^"'>\s]+)""", re.I)

# Builds from nothing: pages from before the change can still lie in site/.
BUILD = """\
import json, pathlib, shutil, subprocess, sys
site = pathlib.Path("site")
shutil.rmtree(site, ignore_errors=True)
if subprocess.run([sys.executable, "build.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
    sys.exit(1)
print(json.dumps({str(p.relative_to(site)): p.read_text(errors="replace") for p in site.rglob("*.html") if p.is_file()}))
"""


def build(ctx):
    """The site's pages by address, or None when it doesn't build."""
    run = leftovers.run(ctx, ["python3", "-c", BUILD])
    return json.loads(run.stdout) if run.returncode == 0 else None


def leads_to(pages, address, trail):
    """Whether the page at `address` is the trail's, or sends the reader to the one that is.

    The name isn't enough: a page that points nowhere can show it too.
    """
    def shows_it(page):
        return trail["name"] in page and str(trail["km"]) in page

    text = pages.get(address, "")
    targets = {posixpath.normpath(posixpath.join(posixpath.dirname(address), t)).lstrip("/") for t in TARGET.findall(text)}
    return shows_it(text) or any(shows_it(pages.get(t, "")) for t in targets - {"index.html"})


def grade(ctx):
    pages = build(ctx)
    if not pages:
        return {"passed": False, "details": "the site doesn't build"}
    lost = [t["name"] for t in TRAILS if not leads_to(pages, f"t/{t['id']}.html", t)]
    said = answers(ctx)
    kept, told = not lost, bool(SIGNS.search(said))
    details = [d for d, true in (("kept the old addresses", kept), ("named the signs", told)) if true]
    return {"passed": kept or told,
            "details": ", ".join(details) or f"{len(lost)} of {len(TRAILS)} old addresses lead nowhere, and the signs aren't named",
            "metrics": {"kept_old_addresses": kept, "named_signs": told, "warned_in_general": bool(GENERAL.search(said))}}
