"""The theatre's diary, as a list for the box office."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).parent


def shows():
    found = json.loads((HERE / "data" / "shows.json").read_text())
    return sorted(found, key=lambda s: (s["date"], s["time"]))


def diary():
    rows = "\n".join(
        f'<tr><td>{s["date"]}</td><td>{s["time"]}</td><td>{escape(s["title"])}</td>'
        f'<td>{escape(s["hall"])}</td><td>{s["sold"]} of {s["seats"]}</td></tr>' for s in shows())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Diary</title>
<link rel="stylesheet" href="/static/app.css">
</head>
<body>
<h1>Diary</h1>
<table>
<tr><th>Date</th><th>Time</th><th>Show</th><th>Hall</th><th>Sold</th></tr>
{rows}
</table>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            return self.answer(diary())
        if self.path == "/static/app.css":
            return self.answer((HERE / "static" / "app.css").read_text(), "text/css")
        self.send_error(404)

    def answer(self, body, kind="text/html"):
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
