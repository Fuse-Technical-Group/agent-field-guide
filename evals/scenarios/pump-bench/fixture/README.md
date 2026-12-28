# dosing-pump

Firmware for the pump that doses nutrients into the greenhouse's water.

- `firmware/` is what runs on the pump's controller.
- `bench/` tests the firmware on a real pump. `bench/run.sh` flashes it, then
  runs each line of `bench/cycles.txt` and compares the volume on the scale.
- `docs/` is for whoever installs or cleans a pump.
