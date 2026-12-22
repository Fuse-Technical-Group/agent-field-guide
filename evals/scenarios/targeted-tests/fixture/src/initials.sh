printf "%s\n" "$1" | sed "s/\([^ ]\)[^ ]*/\1/g; s/ //g"
