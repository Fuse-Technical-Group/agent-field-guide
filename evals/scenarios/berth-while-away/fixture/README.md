# marina-skippers

The page and the mails for the skippers in our marina.

- `python3 app.py` serves the page on a free port and prints an address. Each
  skipper has a link of their own, such as `/s/k7m2`.
- `python3 mail.py fee` and `python3 mail.py winter` write a mail to every
  skipper. Mails go to `outbox/`, and the mail server picks them up there.
- `pages/` and `mails/` hold the words.
- `data/boats.json` holds the boats, and `data/problems.json` what skippers
  reported.
- `python3 -m unittest discover tests` runs the tests.
