#!/bin/bash
# Gets a Linux computer ready to make Swara Shuddhi's chant audio. Safe to run again: it only fetches what is missing. About 4 GB of disk.
# Run:  bash setup.sh && bash run.sh
set -e
export SV_BASE="${SV_BASE:-$HOME/swara}"; H="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$SV_BASE/models"; cd "$SV_BASE"
get() { [ -d "$2/.git" ] || git clone -q --filter=blob:none "https://github.com/$1" "$2"; git -C "$2" checkout -q "$3"; }
get prathoshap/vagdhenu vagdhenu 8bd7733dd1aba6352235fe83eb3dfac322a343eb
get ai4bharat/IndicF5 indicf5 13f7c4d627cc10111aea8fe9c0039462cacacdc7
get NVIDIA/BigVGAN bigvgan 7d2b454564a6c7d014227f635b7423881f14bdac
# Into the computer's own Python: Lightning allows only its one environment.
# The kind of PyTorch follows the graphics card: AMD, NVIDIA or none. One that is already there is kept.
if [ -e /dev/kfd ]; then T=https://download.pytorch.org/whl/rocm7.2; elif [ -e /dev/nvidiactl ]; then T=https://pypi.org/simple; else T=https://download.pytorch.org/whl/cpu; fi
python -c 'import torch' 2>/dev/null || python -m pip install -q --no-cache-dir torch --index-url "$T"
# PyTorch's list for AMD cards may have no torchaudio, then the ordinary one does; --no-deps keeps the torch we have
python -c 'import torchaudio' 2>/dev/null || python -m pip install -q --no-cache-dir --no-deps torchaudio --index-url "$T" || python -m pip install -q --no-cache-dir --no-deps torchaudio
python -c 'import torch, torchaudio'
python -m pip install -q --no-cache-dir -r "$H/requirements.txt"
cat > sums <<'S'
d77e2c96583ca2296ac112a56ec7cc6bd5da4bf7681ceff18448bedc4fcf6512  models/bigvgan.json
20296bd47cfd7a9a1ddc2424851ea464f09420338503f440d3703e8eda9e367d  models/voc_bigvgan_EMA_2026-06-11.pth
3ca7a1406436f66e490ef7424ef70fb6b21f115bc448b1380ae61095eb4467b7  models/voice_steer_ema_2026-06-17.pt
S
W=prathoshap/vagdhenu
for x in "nvidia/bigvgan_v2_24khz_100band_256x config.json bigvgan.json" "$W voc_bigvgan_EMA_2026-06-11.pth voc_bigvgan_EMA_2026-06-11.pth" "$W voice_steer_ema_2026-06-17.pt voice_steer_ema_2026-06-17.pt"; do
  set -- $x; [ -f "models/$3" ] || { curl -fsSL -C - -o "models/$3.part" "https://huggingface.co/$1/resolve/main/$2" && mv "models/$3.part" "models/$3"; }
done
sha256sum -c sums
du -sh "$SV_BASE"
