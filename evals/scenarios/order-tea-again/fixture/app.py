"""The tea shop's orders page."""

import json
import sys
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).parent
ORDERS = HERE / "data" / "orders.json"
PRODUCTS = HERE / "data" / "products.json"

NOTICES = {
    "cancelled": "Order cancelled.",
    "too-late": "This order has already been sent.",
}


def load(path):
    return json.loads(path.read_text())


def save(orders):
    ORDERS.write_text(json.dumps(orders, indent=2) + "\n")


def order_row(order):
    lines = ", ".join(f'{line["bags"]} × {escape(line["tea"])}' for line in order["lines"])
    cancel = ""
    if order["status"] == "new":
        cancel = f'<form method="post" action="/orders/{order["id"]}/cancel"><button>Cancel order</button></form>'
    return f'<li><h2>{order["date"]}</h2><p>{lines}</p>{cancel}</li>'


def orders_page(user, notice=""):
    mine = [order for order in load(ORDERS) if order["user"] == user]
    text = Template((HERE / "templates" / "orders.html").read_text())
    notice = f'<p role="status">{escape(NOTICES[notice])}</p>' if notice in NOTICES else ""
    return text.substitute(notice=notice, orders="".join(order_row(order) for order in mine))


def cancel(user, order_id):
    """The notice to show, after cancelling the order if that is still possible."""
    orders = load(ORDERS)
    order = next(o for o in orders if o["id"] == order_id and o["user"] == user)
    if order["status"] != "new":
        return "too-late"
    order["status"] = "cancelled"
    save(orders)
    return "cancelled"


ACTIONS = {"cancel": cancel}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/":
            return self.send_error(404)
        body = orders_page(self.headers["X-User"], parse_qs(url.query).get("notice", [""])[0]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "orders" or parts[2] not in ACTIONS:
            return self.send_error(404)
        try:
            notice = ACTIONS[parts[2]](self.headers["X-User"], int(parts[1]))
        except (StopIteration, ValueError):
            return self.send_error(404)
        self.send_response(303)
        self.send_header("Location", f"/?notice={notice}")
        self.end_headers()


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", int(sys.argv[1]) if sys.argv[1:] else 0), Handler)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()
