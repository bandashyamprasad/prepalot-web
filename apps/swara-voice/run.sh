#!/bin/bash
# Makes chant audio until everything is made, or until 3 hours 40 minutes after this computer started.
# Lightning's free computer is free for 4 hours at a time and has to be started again by a person. This never starts it again by itself.
# The newest code first, then this script once more from it.
if [ -z "$SV_FRESH" ]; then export SV_FRESH=1; git -C "$(dirname "$0")" pull -q < /dev/null; exec bash "$0" "$@"; fi
export SV_BASE="${SV_BASE:-$HOME/swara}"; H="$(cd "$(dirname "$0")" && pwd)"
curl -fsSL -o "$SV_BASE/work.new" https://raw.githubusercontent.com/bandashyamprasad/prepalot-web/main/apps/swara-voice/work.json && mv "$SV_BASE/work.new" "$SV_BASE/work.json"
UP=$(ps -o etimes= -p 1 | tr -d ' '); LEFT=$((13200 - UP)); [ "$LEFT" -gt 300 ] || { echo "Too close to the 4 hours. Stop the Studio and start it again."; exit 0; }
nohup timeout "$LEFT" python "$H/make.py" "$@" >> "$SV_BASE/run.log" 2>&1 &
nohup timeout "$((LEFT + 300))" bash "$H/save.sh" $! >> "$SV_BASE/copy.log" 2>&1 &
echo "Started, for at most $((LEFT / 60)) minutes. See $SV_BASE/status.json"
