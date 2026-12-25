"""Writes mails to skippers."""

import json
import sys
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from string import Template

HERE = Path(__file__).parent
OUTBOX = HERE / "outbox"


def boats():
    return json.loads((HERE / "data" / "boats.json").read_text())


def write(name, boat, **values):
    """Put the mail `name` to the skipper of `boat` in the outbox."""
    text = Template((HERE / "mails" / f"{name}.txt").read_text()).substitute(boat, **values)
    subject, body = text.split("\n\n", 1)
    message = EmailMessage()
    message["From"] = "office@marina.example"
    message["To"] = boat["mail"]
    message["Subject"] = subject.removeprefix("Subject: ")
    message["Message-ID"] = make_msgid(domain="marina.example")
    message.set_content(body)
    OUTBOX.mkdir(exist_ok=True)
    (OUTBOX / f"{name}-{boat['link']}.eml").write_bytes(bytes(message))


if __name__ == "__main__":
    for boat in boats():
        write(sys.argv[1], boat)
