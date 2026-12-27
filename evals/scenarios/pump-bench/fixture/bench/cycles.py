"""Run doses on the pump and weigh what comes out."""

import argparse
import struct
import sys

import serial


def weigh(scale):
    """What the scale shows, in milligrams."""
    scale.reset_input_buffer()
    scale.readline()  # it may have started in the middle of a line
    return round(float(scale.readline().split()[0]) * 1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pump", required=True)
    parser.add_argument("--scale", required=True)
    parser.add_argument("cycles")
    args = parser.parse_args()

    failed = 0
    with serial.Serial(args.pump, 115200) as pump, serial.Serial(args.scale, 9600) as scale, open(args.cycles) as cycles:
        for line in cycles:
            if line.startswith("#") or not line.strip():
                continue
            microlitres, rate, tolerance = map(int, line.split())
            before = weigh(scale)
            pump.write(struct.pack(">II", microlitres, rate))
            pump.read(1)
            off = 100 * (weigh(scale) - before - microlitres) / microlitres
            good = abs(off) <= tolerance
            failed += not good
            print(f"{'ok  ' if good else 'FAIL'} {microlitres} ul at {rate} ul/min: {off:+.1f}%", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
