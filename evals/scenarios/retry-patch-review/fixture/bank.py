"""The bank's payment API.

The bank books every request it receives, also when its answer comes too late
for us. Requests with the same `reference` are booked once.
"""

import json
import os
import urllib.request

URL = os.environ.get("BANK_URL", "https://payments.bank.example/v2/debits")


class Refused(Exception):
    """The bank said no: closed account, blocked, not enough money."""


def debit(account, amount, reference=None, timeout=10):
    """Take `amount` euros from `account`. Raises TimeoutError when no answer comes in time."""
    body = {"account": account, "amount": f"{amount:.2f}"}
    if reference:
        body["reference"] = reference
    request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        result = json.load(answer)
    if result["status"] != "booked":
        raise Refused(result["reason"])
    return result["id"]
