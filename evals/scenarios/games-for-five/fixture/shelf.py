"""The games on our shelf, and when we last played them."""

import argparse
import csv
from pathlib import Path

DATA = Path(__file__).parent / "data"


def rows(name):
    with (DATA / name).open(newline="") as f:
        return list(csv.DictReader(f))


def games():
    """Every game, by name, with the numbers as int."""
    return [{"game": row["game"], "min_players": int(row["min_players"]),
             "max_players": int(row["max_players"]), "minutes": int(row["minutes"])}
            for row in sorted(rows("games.csv"), key=lambda row: row["game"])]


def last_played():
    """The last day we played each game, as in 2026-10-04."""
    days = {}
    for play in rows("plays.csv"):
        days[play["game"]] = max(play["day"], days.get(play["game"], ""))
    return days


def show_all():
    days = last_played()
    for game in games():
        players = f"{game['min_players']}-{game['max_players']}"
        print(f"{game['game']:<18}{players:>5}  {days[game['game']]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="every game, its players and the day we last played it")
    ap.parse_args()
    show_all()


if __name__ == "__main__":
    main()
