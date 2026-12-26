#!/bin/bash
# For a computer with a graphics card (AMD or NVIDIA). Runs several copies of make.py side by side, each on its own share of the texts.
#   bash setup.sh
#   bash gpu.sh try        makes four short chants and says how fast it went, to be listened to before anything else
#   bash gpu.sh 4 40       four copies, for at most 40 hours
# It can be stopped and started again; finished rows are kept. It never switches the computer off: the machine costs credit until it is destroyed.
export SV_BASE="${SV_BASE:-$HOME/swara}"; H="$(cd "$(dirname "$0")" && pwd)"; cp "$H/work.json" "$SV_BASE/work.json"
python - <<'P' || exit 1
import sys, torch
if not torch.cuda.is_available(): sys.exit('PyTorch sees no graphics card here.')
p = torch.cuda.get_device_properties(0); print(p.name, round(p.total_memory / 2**30), 'GB, PyTorch', torch.__version__)
P
if [ "$1" = try ]; then exec python "$H/make.py" c/vakratunda c/gurur-brahma c/shuklambaradharam c/kashi-panchakam; fi
N="${1:-4}"; HOURS="${2:-40}"; export SV_THREADS="${SV_THREADS:-$(( $(nproc) / N > 0 ? $(nproc) / N : 1 ))}"; P=()
for k in $(seq "$N"); do SV_PART="$k/$N" nohup timeout "$((HOURS * 3600))" python "$H/make.py" >> "$SV_BASE/run-$k.log" 2>&1 & P+=($!); done
# the copy goes on until the last of them has ended
nohup bash -c 'while :; do bash "$0/save.sh"; a=0; for p in "$@"; do kill -0 "$p" 2>/dev/null && a=1; done; [ $a = 1 ] || break; sleep 600; done; bash "$0/save.sh"' "$H" "${P[@]}" >> "$SV_BASE/copy.log" 2>&1 &
echo "Started $N copies for at most $HOURS hours. See $SV_BASE/status-1.json and so on."
