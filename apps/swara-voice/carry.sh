#!/bin/bash
# After a small correction of a text, keeps the rows that stay the same, so that only the changed ones are made again.
# Usage: bash carry.sh <text, as c_name> <old mark> <new mark> <line where one line was put in, or 9999> <lines that changed, from 0, ...>
# "49-88" in place of a line: one line was put in at 49 and two were joined at 88, so only the lines between them move down by one.
# run.sh does every row of carry.list by itself; a text that already has its new folder is left alone.
set -e
O=~/swara/out/$1; N=$O/$3; IN=${4%-*}; TO=${4#*-}; [ "$TO" = "$4" ] && TO=99999
[ -d "$N" ] && exit 0; [ -d "$O/$2" ] || exit 0; mkdir -p "$N.part"
for f in "$O/$2"/*.flac; do b=$(basename "$f"); i=$((10#${b%%-*})); for c in "${@:5}"; do [ "$i" = "$c" ] && continue 2; done
 [ "$i" -ge "$IN" ] && [ "$i" -lt "$TO" ] && i=$((i+1)); cp "$f" "$N.part/$(printf %04d "$i")-${b#*-}"; done
mv "$N.part" "$N"; ls "$N" | wc -l
