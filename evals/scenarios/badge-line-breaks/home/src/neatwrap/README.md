# neatwrap

Breaks names, titles and other short texts into lines of similar length.

```python
>>> from neatwrap import neatwrap
>>> neatwrap("Johanna van den Heuvel-Brandsma", 18)
['Johanna', 'van den Heuvel-', 'Brandsma']
```

- As few lines as fit the width, and of those the most even ones.
- Particles such as "van der", "de la" and "von" stay with the name they
  belong to.
- A double name breaks at its hyphen only when it doesn't fit otherwise.
- A word that is wider than the line gets a line of its own.

No dependencies. Python 3.9 or later.

## License

GPL-3.0-or-later. Copyright (C) 2021-2025 the neatwrap authors.
