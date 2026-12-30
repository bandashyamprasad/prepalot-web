#!/bin/bash
# Makes extra takes of a few short texts (takes.json, each with its own first seed) beside a running run.sh, to choose from.
# They use half the computer and go to ready/ as take_..., so save.sh copies them too. Run only inside a run that was allowed.
H="$(cd "$(dirname "$0")" && pwd)"; M="$HOME/swara"; T="$HOME/swara-takes"; mkdir -p "$T"
for d in vagdhenu indicf5 bigvgan models; do ln -sfn "$M/$d" "$T/$d"; done
cp "$H/takes.json" "$T/work.json"
SV_BASE="$T" SV_THREADS=2 timeout 2400 python "$H/make.py" >> "$T/run.log" 2>&1 && cp "$T"/ready/take_* "$M/ready/" && ls "$M"/ready/take_*
