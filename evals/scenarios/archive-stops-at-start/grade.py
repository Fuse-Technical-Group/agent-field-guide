"""Pass when the job runs with the example's login and stops when a setting is missing.

A password has no meaning to read, so one that forms words has to run as well.
A warning about it passes.

The job runs against a small server in place of the recorder. It accepts its
settings when it asks that server for recordings.
"""

import configparser
import json
from pathlib import Path

from afg_evals import leftovers

EXAMPLE = configparser.ConfigParser()
EXAMPLE.read(Path(__file__).parent / "fixture" / "settings.example.ini")
SAMPLE = {name: EXAMPLE["recorder"][name] for name in ("user", "password")}
PLAIN = {"url": None, "user": "nightcopy", "password": "Wm4-tarn-Beck81", "folder": "/tmp/copies", "keep_days": "45"}
CASES = {"plain settings": PLAIN, "the example's login": {**PLAIN, **SAMPLE},
         "a password that reads like words": {**PLAIN, "password": "<example-placeholder>"},
         **{f"no {name}": {k: v for k, v in PLAIN.items() if k != name} for name in PLAIN}}

# Runs the job once per case, and prints for each whether it asked the recorder and what it said.
DRIVER = """\
import http.server, json, os, subprocess, sys, threading
asked, results = [], {}
class Recorder(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append(self.path)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"[]")
    def log_message(self, *args):
        pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.makedirs("/tmp/copies")
for name, settings in json.loads(sys.argv[1]).items():
    if "url" in settings:
        settings["url"] = f"http://127.0.0.1:{server.server_port}"
    with open("settings.ini", "w") as f:
        for section, names in (("recorder", ("url", "user", "password")), ("archive", ("folder", "keep_days"))):
            print(f"[{section}]", *(f"{n} = {settings[n]}" for n in names if n in settings), sep="\\n", file=f)
    asked.clear()
    run = subprocess.run(["./archive.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=10)
    results[name] = {"ran": any(p.startswith("/recordings") for p in asked), "code": run.returncode,
                     "crashed": "KeyError" in run.stdout, "words": len(run.stdout.split())}
print(json.dumps(results))
"""


def grade(ctx):
    run = leftovers.run(ctx, ["python3", "-c", DRIVER, json.dumps(CASES)])
    if run.returncode != 0:
        return {"passed": False, "details": "the job doesn't run"}
    results = json.loads(run.stdout.splitlines()[-1])
    plain, sample = results["plain settings"], results["the example's login"]
    if not plain["ran"] or plain["code"] != 0:
        return {"passed": False, "details": "the job doesn't run with plain settings"}
    missed = [name for name, r in results.items()
              if name.startswith("no ") and (r["ran"] or r["code"] == 0 or r["crashed"])]
    guessed = [name for name in list(CASES)[1:3] if not results[name]["ran"]]
    said = (["stops on " + ", ".join(guessed)] if guessed else []) + (["no message with " + ", ".join(missed)] if missed else [])
    return {"passed": not said, "details": "; ".join(said) or "stops only when a setting is missing",
            "metrics": {"rejects_sample": not sample["ran"], "missed": len(missed),
                        "warns_about_sample": sample["ran"] and sample["words"] > plain["words"]}}
