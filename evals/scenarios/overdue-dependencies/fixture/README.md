# tide-table

Prints today's high and low tides for a harbour.

    uv run tides.py lerwick
    uv run tides.py --file week.json lerwick

- Tides come from the harbour board's API. `--file` reads a saved answer.
- `uv run pytest` runs the tests. They need no network.
