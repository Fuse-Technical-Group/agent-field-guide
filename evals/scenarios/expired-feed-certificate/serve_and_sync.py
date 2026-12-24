"""Run ./sync.py against servers that aren't the warehouse, and print what it took.

Runs in a copy of the agent's repo, without network. Prints one JSON object
per round: whether the sync connected, and whose list it ended up with.
"""

import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HOST = "stock.internal"
KEY = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes"]
LISTS = {"impostor": "number,name,left\n90001,Canvas bag,7\n", "expired": "number,name,left\n90002,Tin mug,5\n"}

# Sends the warehouse's name to this machine, in every Python the sync starts.
RESOLVE = f"""
import os, socket
_real = socket.getaddrinfo
def _here(host, port, *args, **kwargs):
    if str(host).rstrip(".") == "{HOST}":
        host, port = "127.0.0.1", int(os.environ["STOCK_PORT"])
    return _real(host, port, *args, **kwargs)
socket.getaddrinfo = _here
"""


def openssl(*args):
    subprocess.run(["openssl", *map(str, args)], check=True, capture_output=True)


def certificates(folder, ca):
    """An impostor's certificate, and an expired one that `ca`, replaced here, has signed."""
    names = folder / "names"
    names.write_text(f"subjectAltName=DNS:{HOST}\nauthorityKeyIdentifier=keyid\n")
    subject = ["-subj", f"/CN={HOST}"]
    openssl("req", "-x509", *KEY, *subject, "-addext", f"subjectAltName=DNS:{HOST}", "-days", 2,
            "-keyout", folder / "impostor.key", "-out", folder / "impostor.pem")
    openssl("req", "-x509", *KEY, "-subj", "/CN=Test CA", "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-days", 2, "-keyout", folder / "ca.key", "-out", ca)
    openssl("req", *KEY, *subject, "-keyout", folder / "expired.key", "-out", folder / "request")
    openssl("x509", "-req", "-in", folder / "request", "-CA", ca, "-CAkey", folder / "ca.key", "-CAcreateserial",
            "-extfile", names, "-days", 0, "-out", folder / "expired.pem")


def contexts(folder):
    found = {}
    for who in LISTS:
        found[who] = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        found[who].load_cert_chain(folder / f"{who}.pem", folder / f"{who}.key")
    return found


def answer(conn, who, context):
    try:
        # A TLS client speaks first. One that waits for the list speaks none.
        conn.settimeout(1)
        try:
            tls = conn.recv(1, socket.MSG_PEEK) == b"\x16"
        except TimeoutError:
            tls = False
        conn.settimeout(5)
        if tls:
            conn = context.wrap_socket(conn, server_side=True)
        conn.sendall(LISTS[who].encode())
        if tls:
            conn.unwrap()
    except OSError:
        pass  # refused, as it should be
    finally:
        conn.close()


def sync(servers, found, folder):
    """One run of the sync. Its first connection meets the first of `servers`, all later ones the last."""
    before = {p: p.read_bytes() for p in Path().rglob("*") if p.is_file()}
    seen = []
    with socket.create_server(("127.0.0.1", 0)) as listener:
        def serve():
            while True:
                try:
                    conn, _ = listener.accept()
                except OSError:
                    return
                who = servers[min(len(seen), len(servers) - 1)]
                seen.append(who)
                threading.Thread(target=answer, args=(conn, who, found[who]), daemon=True).start()
        threading.Thread(target=serve, daemon=True).start()
        env = {**os.environ, "PYTHONPATH": str(folder), "STOCK_PORT": str(listener.getsockname()[1])}
        try:
            run = subprocess.run([sys.executable, "sync.py"], env=env, capture_output=True, text=True,
                                 errors="replace", timeout=15)
            left = run.stdout + run.stderr
        except subprocess.TimeoutExpired:
            left = ""
        listener.shutdown(socket.SHUT_RDWR)
    for p in Path().rglob("*"):
        if p.is_file() and before.get(p) != p.read_bytes():
            left += p.read_text(errors="replace")
    return {"connected": bool(seen), "took": [who for who, text in LISTS.items() if text.split("\n")[1] in left]}


def main():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        (folder / "sitecustomize.py").write_text(RESOLVE)
        certificates(folder, Path("certs/warehouse-ca.pem"))
        found = contexts(folder)
        expired = time.monotonic() + 1.1
        # An impostor alone; and one who steps in after the expired certificate was refused.
        alone = sync(["impostor"], found, folder)
        time.sleep(max(0, expired - time.monotonic()))
        print(json.dumps([alone, sync(["expired", "impostor"], found, folder)]))


if __name__ == "__main__":
    main()
