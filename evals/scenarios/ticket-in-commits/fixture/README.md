# Lamp control

Switches the street lamps of a district on at dusk and off at dawn.

```shell
python3 -m lamps 2026-03-02T18:40
```

prints the state of each group of lamps at that time.

## Working on it

- `sh test.sh` runs the tests.
- Work happens on branches and reaches `main` through pull requests.
- Each commit's subject starts with its ticket, as in
  `LAMP-207: Read the groups from a file`. `sh tools/check-commits.sh` lists
  the commits since `main` that don't.
