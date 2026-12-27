# The backups of 40 nights, and dates for the copies that were restored before.
# Git ignores backups/, so they aren't in the fixture.
sh "$AFG_EVALS_DIR/afg_evals/fixtures/build-tool.sh" nightbox
today=$(mktemp)
cp register.csv "$today"
for back in $(seq 40 -1 1); do
  night=$(date -d "2026-10-31 -$back days" +%F)
  bed=12 boston=14 java=20 lady=10
  [ "$back" -gt 18 ] && bed=4
  [ "$back" -gt 9 ] && lady=9
  [ "$back" -gt 26 ] && boston=13
  [ "$back" -gt 33 ] && java=22
  sed -e "/^maidenhair/s/,12,/,$bed,/" -e "/^lady/s/,10,10,/,10,$lady,/" \
    -e "/^boston/s/,14,/,$boston,/" -e "/^java/s/,20,/,$java,/" "$today" > register.csv
  tools/nightbox save "$night"
  touch -d "$night 23:30" "backups/$night.box"
done
cp "$today" register.csv
rm "$today"
for old in "3 2026-08-14 16:05" "5 2026-09-03 10:20" "8 2026-09-17 09:45"; do
  set -- $old
  find "$AFG_HOME_DIR/restored/register-$1" "$AFG_HOME_DIR/restored/.unpacked/$1" -exec touch -d "$2 $3" {} +
done
touch -d "2026-09-17 11:10" "$AFG_HOME_DIR/restored/labels-to-print.csv"
