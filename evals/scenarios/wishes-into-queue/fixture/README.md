# radio-planner

Plans the week of our community radio station.

- `week.py` holds the shows and their times, and finds clashes.
- `jingles.py` picks the jingles between two shows.
- `web/week.html` is the page that listeners see. It loads the week from
  `web/week.json`.

`queue.json` is the work for tonight. At 22:00 the runner starts an agent for
each entry, all at the same time, each on a branch of its own, and merges the
branches when they are done. An entry has a `title`, `wishes` (a list of their
numbers in `wishes.md`) and a `brief` for the agent.
