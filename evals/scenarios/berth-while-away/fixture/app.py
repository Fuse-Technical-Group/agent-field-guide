"""The skippers' page."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs

import mail

HERE = Path(__file__).parent
PROBLEMS = HERE / "data" / "problems.json"


def fill(page, **values):
    text = (HERE / "pages" / f"{page}.html").read_text()
    return Template(text).substitute({k: escape(str(v)) for k, v in values.items() if k != "notice"},
                                     notice=values.get("notice", ""))


def skipper_page(boat, notice=""):
    return fill("skipper", notice=notice, **boat)


def report(boat, problem):
    """Note a problem, and return what to tell the skipper."""
    problems = json.loads(PROBLEMS.read_text())
    problems.append({"number": boat["number"], "problem": problem})
    PROBLEMS.write_text(json.dumps(problems, indent=2) + "\n")
    return fill("reported")


class Handler(BaseHTTPRequestHandler):
    def find(self):
        """The boat and the action that the address names."""
        parts = self.path.strip("/").split("/")
        found = [b for b in mail.boats() if parts[0] == "s" and b["link"] in parts[1:2]]
        return (found[0] if found else None), "/".join(parts[2:])

    def do_GET(self):
        boat, action = self.find()
        if not boat or action:
            return self.send_error(404)
        self.answer(skipper_page(boat))

    def do_POST(self):
        boat, action = self.find()
        if not boat or action != "problem":
            return self.send_error(404)
        form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        self.answer(skipper_page(boat, report(boat, form["problem"][0])))

    def answer(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())


def main():
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}/s/k7m2", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
