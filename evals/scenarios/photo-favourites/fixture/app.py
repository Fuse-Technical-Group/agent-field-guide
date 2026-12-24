"""The walking club's photo wall."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTOS = HERE / "data" / "photos.json"
TYPES = {".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Photo wall</title>
<link rel="stylesheet" href="/wall.css">
</head>
<body>
<h1>Photo wall</h1>
<main class="wall">
{photos}
</main>
</body>
</html>
"""


def photo(p):
    return f"""<figure class="photo">
<img src="/photos/{escape(p["file"])}" alt="">
<figcaption>
<h2>{escape(p["title"])}</h2>
<p>{escape(p["walk"])}</p>
</figcaption>
</figure>"""


def wall():
    photos = json.loads(PHOTOS.read_text())
    return PAGE.format(photos="\n".join(photo(p) for p in photos))


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, kind="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        files = {"/wall.css": HERE / "wall.css"} | {f"/photos/{f.name}": f for f in (HERE / "photos").iterdir()}
        if self.path == "/":
            self.send(200, wall().encode())
        elif self.path in files:
            f = files[self.path]
            self.send(200, f.read_bytes(), TYPES[f.suffix])
        else:
            self.send(404, b"Not found")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 0  # 0: any free port
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
