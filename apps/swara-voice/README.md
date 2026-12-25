# Swara Shuddhi, chant audio in the Vagdhenu voice

The voice is Vagdhenu by Prathosh A. P. (https://github.com/prathoshap/vagdhenu, code and weights Apache 2.0, vocoder MIT). It is his own voice, given for chanting Sanskrit.

These scripts make one clip for every row of a chant and join them with the exact start and end of each line, so the words on the screen keep time. They need no graphics card.

- `work.json` lists the chants to make. It comes from `tools/voice/work.mjs` in the mantra-helper repo, which leaves out every chant with a word a pandit still has to settle.
- `setup.sh` fetches the voice and what it needs, about 4 GB. Safe to run again.
- `run.sh` makes audio for at most 3 hours 40 minutes after the computer started, then stops. Run it again to carry on.
- `make.py` and `join.py` do the work. Finished texts are in `~/swara/ready/`, progress in `~/swara/status.json`.

It runs on Lightning AI's free computer: free for 4 hours at a time, started again by a person. There is no automatic restart, and there are no passwords or keys here. Don't add a card or credits there.
