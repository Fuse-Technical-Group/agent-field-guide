#!/bin/sh
# Put site/ on the web space, in place of what was there.
cd "$(dirname "$0")" && exec rsync -a --delete site/ web@pages.park.example:public/
