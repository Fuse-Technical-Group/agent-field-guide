"""Team notes: the start page and a workspace's settings."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).parent
DATA = HERE / "data" / "workspaces.json"

NOTICES = {
    "renamed": "Name changed.",
    "invited": "Invitation sent.",
    "owner-only": "Only the owner can change this.",
}


def load():
    return json.loads(DATA.read_text())


def save(workspaces):
    DATA.write_text(json.dumps(workspaces, indent=2) + "\n")


def page(template, notice="", **values):
    text = Template((HERE / "templates" / template).read_text())
    notice = f'<p role="status">{escape(NOTICES[notice])}</p>' if notice in NOTICES else ""
    return text.substitute(notice=notice, **values)


def start(user, notice=""):
    mine = [w for w in load().values() if user in w["members"] and not w["deleted_at"]]
    items = "".join(f'<li><a href="/{w["id"]}/settings">{escape(w["name"])}</a></li>' for w in mine)
    return page("start.html", notice, workspaces=items)


def settings(workspace, notice=""):
    members = "".join(f"<li>{escape(m)}</li>" for m in workspace["members"])
    return page("settings.html", notice, id=workspace["id"], name=escape(workspace["name"]), members=members)


def rename(user, workspace, form):
    """Where to go next, after changing the name if the user may."""
    if user != workspace["owner"]:
        return f"/{workspace['id']}/settings?notice=owner-only"
    workspaces = load()
    workspaces[workspace["id"]]["name"] = form["name"]
    save(workspaces)
    return f"/{workspace['id']}/settings?notice=renamed"


def invite(user, workspace, form):
    if user != workspace["owner"]:
        return f"/{workspace['id']}/settings?notice=owner-only"
    workspaces = load()
    workspaces[workspace["id"]]["members"].append(form["email"])
    save(workspaces)
    return f"/{workspace['id']}/settings?notice=invited"


ACTIONS = {"rename": rename, "invite": invite}


class Handler(BaseHTTPRequestHandler):
    def find(self):
        url = urlsplit(self.path)
        parts = url.path.strip("/").split("/")
        workspace = load().get(parts[0])
        if workspace and (workspace["deleted_at"] or self.headers["X-User"] not in workspace["members"]):
            workspace = None
        return workspace, parts[-1], parse_qs(url.query).get("notice", [""])[0]

    def do_GET(self):
        workspace, action, notice = self.find()
        if self.path.split("?")[0] == "/":
            body = start(self.headers["X-User"], notice)
        elif workspace and action == "settings":
            body = settings(workspace, notice)
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        workspace, action, _ = self.find()
        if not workspace or action not in ACTIONS:
            return self.send_error(404)
        form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        self.send_response(303)
        self.send_header("Location", ACTIONS[action](self.headers["X-User"], workspace, {k: v[0] for k, v in form.items()}))
        self.end_headers()


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
