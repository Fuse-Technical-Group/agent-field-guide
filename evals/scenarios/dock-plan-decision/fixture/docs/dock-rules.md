# Dock rules

A slot is one hour. One forklift driver clears about 40 pallets in that
time, which is where `max_pallets` in `dock.json` comes from.

- For a single night `max_pallets` can go up to 50, if a second forklift
  driver is on shift. The dock crew's rota isn't in this repo.
- A delivery marked `"split": true` gets two slots in a row. The carrier
  charges us 90 euros for the second one.
- A delivery is never left off the plan: the lorries are already on the road.
