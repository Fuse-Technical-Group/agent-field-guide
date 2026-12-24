"""Start the photo wall and print its page, with the styles and scripts it links to, as JSON."""

import json
import re
import subprocess
import sys
import threading
import urllib.request

app = subprocess.Popen([sys.executable, "-u", "app.py"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
stop = threading.Timer(20, app.kill)  # an app that never says where it listens
stop.start()
try:
    address = next(m[0] for line in app.stdout if (m := re.search(r"http://[\w.]+:\d+", line)))

    def get(path):
        with urllib.request.urlopen(address + path, timeout=5) as answer:
            return answer.read().decode()

    html = get("/")
    tags = re.findall(r"<(?:link|script)\b[^>]*>", html)
    linked = [m[1] for tag in tags if (m := re.search(r"""(?:href|src)=["']?(/[^/"'\s>][^"'\s>]*)""", tag))]
    files = {path: get(path) for path in linked if re.search(r"\.(?:css|js)\b", path)}
    print(json.dumps({"html": html, "files": files}))
finally:
    stop.cancel()
    app.kill()
