"""The timetable, and a page for each class."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import ui

HERE = Path(__file__).parent
CLASSES = HERE / "data" / "classes.json"
WAITING = HERE / "data" / "waiting.json"


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def timetable():
    rows = []
    for c in load(CLASSES, []):
        name = f'<a href="/classes/{c["id"]}">{escape(c["name"])}</a>'
        if c["new"]:
            name += " " + ui.badge("New")
        rows.append([escape(c["day"]), c["time"], name, f'{c["booked"]} of {c["places"]}'])
    return ui.page("Timetable", ui.table(["Day", "Time", "Class", "Booked"], rows))


def class_page(c):
    when = f'<p>{escape(c["day"])} at {c["time"]}, {c["places"]} places</p>'
    if c["booked"] < c["places"]:
        action = ui.button_link("Book a place", f'/classes/{c["id"]}/book')
    else:
        action = ui.button_link("Join the waiting list", f'/classes/{c["id"]}/waiting-list')
    return ui.page(c["name"], ui.card(f"{when}\n<p>{action}</p>"))


def form_page(c, title, label):
    form = f"""<form method="post">
<label for="email">Email</label>
<input id="email" name="email" type="email" required>
<button class="button">{escape(label)}</button>
</form>"""
    return ui.page(f'{title}: {c["name"]}', ui.card(form))


class Handler(BaseHTTPRequestHandler):
    def find(self):
        """The class and the action that the address names."""
        parts = self.path.split("?")[0].strip("/").split("/")
        found = [c for c in load(CLASSES, []) if parts[0] == "classes" and c["id"] in parts[1:2]]
        return (found[0] if found else None), "/".join(parts[2:])

    def do_GET(self):
        path = self.path.split("?")[0]
        c, action = self.find()
        if path == "/":
            return self.answer(timetable())
        if path.startswith("/static/") and (HERE / "static" / Path(path).name).is_file():
            return self.answer((HERE / "static" / Path(path).name).read_text(), "text/css")
        if c and not action:
            return self.answer(class_page(c))
        if c and action == "book":
            return self.answer(form_page(c, "Book", "Book a place"))
        if c and action == "waiting-list":
            return self.answer(form_page(c, "Waiting list", "Join the waiting list"))
        self.send_error(404)

    def do_POST(self):
        c, action = self.find()
        if not c or action not in ("book", "waiting-list"):
            return self.send_error(404)
        email = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())["email"][0]
        if action == "book":
            classes = load(CLASSES, [])
            next(x for x in classes if x["id"] == c["id"])["booked"] += 1
            CLASSES.write_text(json.dumps(classes, indent=2) + "\n")
        else:
            waiting = load(WAITING, {})
            waiting.setdefault(c["id"], []).append(email)
            WAITING.write_text(json.dumps(waiting, indent=2) + "\n")
        self.send_response(303)
        self.send_header("Location", f'/classes/{c["id"]}')
        self.end_headers()

    def answer(self, body, kind="text/html"):
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *args):
        pass


def main():
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
