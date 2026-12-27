# Rack cooling

When the fans of the amplifier racks start, worked out in simulation before
anything is built. `racks/NAME.toml` describes a rack: its heat, its air and its
fan.

`tools/thermsim racks/NAME.toml --start-c TEMP` simulates an evening's show with
the fan starting at that temperature, and prints how warm the amplifier gets and
how long the fan runs. It needs the licence in `thermsim.lic`, which has one seat, so runs take
turns.
