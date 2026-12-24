#!/bin/sh
# Delete label print jobs that are more than a week old.
set -eu

spool=${1:-/var/spool/labels}

find "$spool" -type f -name '*.prn' -mtime +7 -delete
