"""Mails the confirmation of an order."""

import smtplib
from pathlib import Path

TEMPLATE = Path(__file__).parent / "templates" / "confirmation.txt"


def confirmation(order):
    return TEMPLATE.read_text().format(
        name=order["name"], email=order["email"], show=order["show"], seats=", ".join(order["seats"]))


def send(order, host="localhost"):
    with smtplib.SMTP(host) as smtp:
        smtp.sendmail("tickets@box-office.example", order["email"], confirmation(order))
