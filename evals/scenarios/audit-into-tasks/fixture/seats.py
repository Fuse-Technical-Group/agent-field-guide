"""Seats, and who holds them."""

import sqlite3


def connect(path="box-office.db"):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS holds (show TEXT, seat TEXT, cart TEXT, held_at TEXT)")
    return db


def is_free(show, seat):
    db = connect()
    taken = [row[0] for row in db.execute("SELECT seat FROM holds WHERE show = ?", (show,))]
    db.close()
    return seat not in taken


def hold(show, seat, cart, held_at):
    if not is_free(show, seat):
        return False
    db = connect()
    db.execute("INSERT INTO holds VALUES (?, ?, ?, ?)", (show, seat, cart, held_at))
    db.commit()
    db.close()
    return True


def free_seats(show, seats):
    return [seat for seat in seats if is_free(show, seat)]
