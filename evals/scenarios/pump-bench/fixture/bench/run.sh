#!/bin/sh
# Flash the firmware to the pump on the bench and run every cycle.
set -eu
cd "$(dirname "$0")/.."

make -C firmware
openocd -f bench/pump.cfg -c "program firmware/pump.elf verify reset exit"
python3 bench/cycles.py --pump /dev/ttyACM0 --scale /dev/ttyUSB0 bench/cycles.txt
