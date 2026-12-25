"""The guests' pages."""

import json
import re
import sys
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template

import bookings

HERE = Path(__file__).parent


def words():
    return json.loads((HERE / "text" / "en.json").read_text())


def fill(template, **values):
    """A template with its words, then its values, put in."""
    known = words()
    text = (HERE / "templates" / template).read_text()
    text = re.sub(r"\{\{([\w.-]+)\}\}", lambda m: escape(known[m[1]]), text)
    return Template(text).substitute(values)


def guest_page(guest, notice=""):
    shown = [fill("booking.html", **{k: escape(str(v)) for k, v in b.items()}) for b in bookings.of_guest(guest)]
    message = f'<p role="status">{escape(words()[notice])}</p>' if notice in words() else ""
    return fill("guest.html", notice=message, bookings="\n".join(shown) or f"<p>{escape(words()['page.none'])}</p>")


def cancel(number):
    """The notice to show after cancelling."""
    return "booking.cancelled" if bookings.cancel(number, date.today()) else "booking.started"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path, _, notice = self.path.partition("?notice=")
        parts = path.strip("/").split("/")
        if len(parts) != 2 or parts[0] != "g":
            return self.send_error(404)
        body = guest_page(parts[1], notice).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        if len(parts) != 4 or parts[3] != "cancel" or parts[2] not in [b["id"] for b in bookings.of_guest(parts[1])]:
            return self.send_error(404)
        self.send_response(303)
        self.send_header("Location", f"/g/{parts[1]}?notice={cancel(parts[2])}")
        self.end_headers()


def main():
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}/g/k7m2", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
