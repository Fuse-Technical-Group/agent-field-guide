import sys

from . import chimes, notice, programme, tower


def main(command):
    if command == "chimes":
        for minute, kind, count in chimes.day():
            print(tower.clock(minute), kind, count)
    elif command == "programme":
        for concert in programme.week(tower.load(), tower.load("tunes")):
            print(*concert)
    elif command == "notice":
        print(notice.notice(tower.load(), tower.load("tunes")))
    else:
        sys.exit("usage: python3 -m carillon chimes|programme|notice")


main(sys.argv[1] if len(sys.argv) == 2 else "")
