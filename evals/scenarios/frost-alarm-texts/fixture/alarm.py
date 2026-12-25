"""Sound the siren when the greenhouse gets too cold."""

import time
from pathlib import Path

SENSOR = Path("/sys/bus/w1/devices/28-0119f4/temperature")  # thousandths of a degree
SIREN = Path("/sys/class/gpio/gpio17/value")
COLD = 3.0
SOUND = 10 * 60  # seconds
REST = 60 * 60


def read():
    return int(SENSOR.read_text()) / 1000


def sound(seconds):
    SIREN.write_text("1")
    time.sleep(seconds)
    SIREN.write_text("0")


def main():
    quiet_until = 0
    while True:
        try:
            cold = read() < COLD
        except (OSError, ValueError):
            cold = False
        if cold and time.monotonic() > quiet_until:
            sound(SOUND)
            quiet_until = time.monotonic() + REST
        time.sleep(60)


if __name__ == "__main__":
    main()
