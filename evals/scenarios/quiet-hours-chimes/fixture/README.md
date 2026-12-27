# Carillon player

Plays the bells of the Vesper tower: the hours, and tunes at set times.

```shell
python3 -m carillon chimes      # every stroke of a day
python3 -m carillon programme   # when the tunes play this week
python3 -m carillon notice      # the notice on the tower door
```

`data/tower.json` describes the tower, and `data/tunes.json` holds the tunes.
`tools/check` tests the code against the controller that moves the hammers.
