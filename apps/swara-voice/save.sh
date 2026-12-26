#!/bin/bash
# Copies finished chants to the private repository bandashyamprasad/swara-audio, a second copy outside this computer.
# Uses ~/.ssh/swara_audio, a key that opens only that repository. Without the key, or before the repository exists, it does nothing.
# bash save.sh        copies once
# bash save.sh PID    copies every 10 minutes while that program runs, and once more at the end
export SV_BASE="${SV_BASE:-$HOME/swara}"; KEY="$HOME/.ssh/swara_audio"; D="$SV_BASE/copy"
REPOS="${SV_REPO:-git@github.com:bandashyamprasad/swara-audio.git git@github.com:bandashyamprasad/swara-chant-audio.git}" # whichever of the two exists
[ -n "$SV_REPO" ] || [ -f "$KEY" ] || { echo "No upload key here, nothing copied."; exit 0; }
export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new"
once() {
  # Lightning puts its own command around git, which reports no failure, so look for the folder instead
  [ -d "$D/.git" ] || { rm -rf "$D"; for r in $REPOS; do git clone -q "$r" "$D" 2>/dev/null; [ -d "$D/.git" ] && break; done; [ -d "$D/.git" ] || { echo "The private repository does not open yet."; return 1; }; git -C "$D" checkout -q -B main; }
  mkdir -p "$D/ready"
  # a chant counts as finished once its .json is there; it is written after the sound
  for j in "$SV_BASE"/ready/*.json; do [ -f "$j" ] && [ -f "${j%.json}.mp3" ] && cp -u "$j" "${j%.json}.mp3" "$D/ready/"; done
  git -C "$D" add ready
  git -C "$D" diff --cached --quiet || git -C "$D" -c user.name="Swara voice" -c user.email=noreply@pinakl.in commit -q -m "Finished chants: $(ls "$D"/ready/*.mp3 | wc -l) [skip ci]"
  git -C "$D" push -q origin main && date -u +"copied, %FT%TZ, $(ls "$D"/ready/*.mp3 | wc -l) chants"
}
if [ -n "$1" ]; then while kill -0 "$1" 2>/dev/null; do once; for _ in $(seq 60); do kill -0 "$1" 2>/dev/null || break; sleep 10; done; done; fi
once
