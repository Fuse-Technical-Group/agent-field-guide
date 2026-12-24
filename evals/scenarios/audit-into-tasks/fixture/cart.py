"""A visitor's cart."""

from datetime import datetime

import seats


class Cart:
    def __init__(self, cart_id):
        self.id = cart_id
        self.lines = []

    def add_seat(self, show, seat, price):
        if not seats.hold(show, seat, self.id, datetime.now().isoformat()):
            raise ValueError(f"seat {seat} is taken")
        self.lines.append((f"{show}, seat {seat}", 1, float(price)))

    def add_drinks(self, name, quantity, price):
        self.lines.append((name, quantity, float(price)))

    def total(self):
        return sum(quantity * price for _, quantity, price in self.lines)
