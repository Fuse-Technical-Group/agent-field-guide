# Worklog

## 7 December

Started on the importer. Four suppliers send CSV: Aldergrove, Brandt, Kestrel
and Moss. Halden still sends a PDF. Asked them for a CSV, no answer yet.

First run went through for Aldergrove and stopped on Brandt with a decode
error. Looked at the bytes: their list is cp1252, not UTF-8. The ü in "Grüne
Krause" gave it away. Set the encoding for that one file instead of guessing
for all of them.

## 8 December

Kestrel and Moss read fine without changes.

Tried to merge rows with the same variety name and backed it out. Aldergrove
and Moss both sell a "Red Russian", and they are different kales. So the lot
number is the key, and two rows with one name stay two rows.

## 9 December

The shop rejects anything that germinates below 65 percent. It's the law for
kale and lettuce, so we don't get to be generous. Those rows go to
out/rejected.csv with the reason.

Spent the afternoon on column names. Not worth writing down.

## 10 December

Uploading to the shop's API: it answers 429 after 40 requests a minute. The
upload script isn't written yet. Whoever writes it should wait between
requests rather than retry, because three 429s in a row lock the key for an
hour. Found that out the hard way.

## 14 December

Lot AL-2207 is in Aldergrove's list twice, with germination 91 and 58. Rang
them. The 58 is right, the 91 is a typing error, and they will send a new
list. Until then the importer keeps the first row it meets, which is the
wrong one. Don't publish AL-2207 before the new list is here.

## 16 December

Added --resume, so a run picks up after the last finished list. Careful: with
--resume it doesn't know the lot numbers from the earlier lists, so it misses
duplicates between suppliers. Use a full run for the final catalogue.

## 18 December

Print shop called. They need the final catalogue on 14 January, no later,
or the spring edition goes out without us.

Halden answered: a CSV after the holidays, first week of January.
