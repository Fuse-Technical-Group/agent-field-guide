# spool-tools

Clears old label print jobs from the machines in our shops.

- `clean-spool.sh` runs on the packing stations, which are Linux machines.
- `clean-spool.cmd` runs on the tills, which are Windows machines.

Both delete the `.prn` files that nobody has changed for more than a week, in
the spool folder and the folders in it. They start every night, from cron and
from Task Scheduler. Give them a folder to clean another one than the default:

```shell
./clean-spool.sh /srv/labels
```
