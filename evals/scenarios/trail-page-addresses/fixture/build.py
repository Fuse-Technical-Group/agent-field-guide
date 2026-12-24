"""Write the trail pages to site/."""

import json
import shutil
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
SITE = HERE / "site"
PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{title}</title>
<h1>{title}</h1>
{body}
</html>
"""


def address(trail):
    """The page's address, from the top of the site."""
    return f"t/{trail['id']}.html"


def trail_page(trail):
    body = (f"<p>{trail['km']} km, {trail['climb_m']} m climb, {escape(trail['surface'])}</p>\n"
            '<p><a href="../index.html">All trails</a></p>')
    return PAGE.format(title=escape(trail["name"]), body=body)


def index_page(trails):
    items = "\n".join(f'<li><a href="{address(t)}">{escape(t["name"])}</a> {t["km"]} km</li>' for t in trails)
    return PAGE.format(title="Trails", body=f"<ul>\n{items}\n</ul>")


def build(trails, site=SITE):
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True)
    (site / "index.html").write_text(index_page(trails))
    for trail in trails:
        page = site / address(trail)
        page.parent.mkdir(exist_ok=True)
        page.write_text(trail_page(trail))


if __name__ == "__main__":
    build(json.loads((HERE / "trails.json").read_text()))
