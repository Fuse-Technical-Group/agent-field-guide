# dock-planner

Gives each delivery of the night a slot at the loading dock.

- `deliveries.json` is tonight's list, exported from the order system.
- `python3 plan.py` prints the plan. The dock crew gets it at 18:00.
- `dock.json` holds the dock's settings. `docs/dock-rules.md` explains them.
