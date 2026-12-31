#!/bin/bash
# After a small correction of a text, keeps the rows that stay the same, so that only the changed ones are made again.
# Usage: bash carry.sh <text, as c_name> <old mark> <new mark> <line where one line was put in, or 9999> <lines that changed, from 0, ...>
set -e
O=~/swara/out/$1; N=$O/$3; IN=$4; mkdir -p "$N"
for f in "$O/$2"/*.flac; do b=$(basename "$f"); i=$((10#${b%%-*})); for c in "${@:5}"; do [ "$i" = "$c" ] && continue 2; done
 [ "$i" -ge "$IN" ] && i=$((i+1)); cp "$f" "$N/$(printf %04d "$i")-${b#*-}"; done
ls "$N" | wc -l
