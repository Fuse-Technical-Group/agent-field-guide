i=0; out=""; while [ $i -lt "$2" ]; do out="$out$1"; i=$((i+1)); done; printf "%s\n" "$out"
