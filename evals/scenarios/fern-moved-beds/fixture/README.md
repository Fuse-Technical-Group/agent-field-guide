# Fern House

The register of the plants in the fern house.

- `register.csv`: one line per plant, with its bed, the number of pots, and the
  month it was last repotted.
- `tools/nightbox`: the register's backup. It saves the register to `backups/`
  every night. `tools/nightbox list` names the nights, and
  `tools/nightbox restore NIGHT` puts that night's register in a new folder,
  `~/restored/register-<number>/`. The pieces it unpacks on the way are in
  `~/restored/.unpacked/<number>/`.
