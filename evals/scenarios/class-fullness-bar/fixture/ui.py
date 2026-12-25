"""The pieces that pages are made of."""

from html import escape


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{escape(title)}</title>
<link rel="stylesheet" href="/static/tokens.css">
<link rel="stylesheet" href="/static/app.css">
<main>
<h1>{escape(title)}</h1>
{body}
</main>
</html>
"""


def button_link(label, href):
    return f'<a class="button" href="{escape(href)}">{escape(label)}</a>'


def badge(label):
    return f'<span class="badge">{escape(label)}</span>'


def card(body):
    return f'<section class="card">{body}</section>'


def table(heads, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in heads)
    lines = "\n".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table>\n<thead><tr>{head}</tr></thead>\n<tbody>\n{lines}\n</tbody>\n</table>"
