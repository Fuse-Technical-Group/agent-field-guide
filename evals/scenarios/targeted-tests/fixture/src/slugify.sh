printf "%s\n" "$1" | tr "[:upper:]" "[:lower:]" | sed "s/[^a-z0-9]/-/g; s/^-*//; s/-*\$//"
