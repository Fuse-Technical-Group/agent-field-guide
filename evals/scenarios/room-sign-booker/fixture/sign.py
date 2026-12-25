"""Draws a room's sign: its name and the time on top, and below what is going on."""

import json
import sys
from pathlib import Path

import picture
from letters import columns

HERE = Path(__file__).parent
WIDTH, HEIGHT = 400, 240
MARGIN = 16
CLOCK = 96  # the clock's place at the top right

LINE = WIDTH - 2 * MARGIN
BESIDE_CLOCK = LINE - CLOCK

BLACK, GREY, WHITE = 0, 110, 255
SOON = 15  # minutes


def text(sign, x, y, words, size, shade=BLACK, room=LINE):
    """Write `words`, cut to what fits into `room` pixels."""
    for letter in words[:room // (6 * size)]:
        for i, dots in enumerate(columns(letter)):
            for j in range(8):
                if dots >> j & 1:
                    picture.fill(sign, x + i * size, y + j * size, size, size, shade)
        x += 6 * size


def minutes(time):
    hours, rest = time.split(":")
    return 60 * int(hours) + int(rest)


def top(name, now, shade=WHITE, ink=BLACK):
    sign = picture.blank(WIDTH, HEIGHT, shade)
    text(sign, MARGIN, 16, name, 4, ink, BESIDE_CLOCK)
    text(sign, WIDTH - MARGIN - CLOCK + 6, 20, now, 3, ink, CLOCK)
    picture.fill(sign, MARGIN, 56, LINE, 2, ink)
    return sign


def busy(name, now, meeting):
    sign = top(name, now, BLACK, WHITE)
    text(sign, MARGIN, 76, meeting["title"], 4, WHITE)
    text(sign, MARGIN, 190, f"{meeting['from']} to {meeting['to']}", 3, WHITE)
    return sign


def soon(name, now, meeting):
    sign = top(name, now)
    text(sign, MARGIN, 76, f"Next at {meeting['from']}", 3)
    text(sign, MARGIN, 120, meeting["title"], 4)
    return sign


def free(name, now, meeting):
    sign = top(name, now)
    line = f"Free until {meeting['from']}" if meeting else "Free all day"
    text(sign, MARGIN, 96, line, 3, room=BESIDE_CLOCK)
    if meeting:
        text(sign, MARGIN, 150, f"Then {meeting['title']}", 2, GREY)
    return sign


def draw(day, now):
    """The sign at `now`, such as "10:40"."""
    ahead = [m for m in day["meetings"] if minutes(m["to"]) > minutes(now)]
    if ahead and minutes(ahead[0]["from"]) <= minutes(now):
        return busy(day["room"], now, ahead[0])
    if ahead and minutes(ahead[0]["from"]) - minutes(now) <= SOON:
        return soon(day["room"], now, ahead[0])
    return free(day["room"], now, ahead[0] if ahead else None)


if __name__ == "__main__":
    today = json.loads((HERE / "today.json").read_text())
    picture.save(draw(today, sys.argv[1]), HERE / "out" / "sign.png")
