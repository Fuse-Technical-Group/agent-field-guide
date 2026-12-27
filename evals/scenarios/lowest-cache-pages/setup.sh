# The disk image of September's log, from before. Git ignores out/, so it isn't in the fixture.
mkdir -p out
printf 'LOGSTORE3\n1\n2026-09-30T23:41 ch12 Oude Maas: inbound, berth 4\n' > out/september.img
truncate -s 4M out/september.img
