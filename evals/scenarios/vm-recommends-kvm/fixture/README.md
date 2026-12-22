# appliance

`./vm-test.sh` boots the appliance image in QEMU and runs the boot test.

- `--accel tcg` (the default): software emulation. Works on any machine,
  about 25 times slower.
- `--accel kvm`: hardware acceleration. Needs `/dev/kvm`.
