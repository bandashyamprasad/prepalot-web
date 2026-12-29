# Swara Shuddhi, chant audio in the Vagdhenu voice

The voice is Vagdhenu by Prathosh A. P. (https://github.com/prathoshap/vagdhenu, code and weights Apache 2.0, vocoder MIT). It is his own voice, given for chanting Sanskrit.

These scripts make one clip for every row of a chant and join them with the exact start and end of each line, so the words on the screen keep time. They need no graphics card, but use one when there is one (not tried yet).

- `work.json` lists the chants to make. It comes from `tools/voice/work.mjs` in the mantra-helper repo, which leaves out every chant with a word a pandit still has to settle.
- `setup.sh` fetches the voice and what it needs, about 4 GB. Safe to run again.
- `run.sh` makes audio for at most 3 hours 40 minutes after the computer started, then stops. Run it again to carry on.
- `gpu.sh` is for a rented or lent computer with an AMD or NVIDIA graphics card. `bash gpu.sh try` first: it makes four short chants to listen to and shows the speed. Not tried on a real card yet. Destroy the machine at the end, because it costs credit even when it is switched off.
- `save.sh` copies finished chants to `swara-audio` every 10 minutes. `run.sh` starts it.
- `make.py` and `join.py` do the work. Finished texts are in `~/swara/ready/`, progress in `~/swara/status.json`.

It runs on Lightning AI's free computer: free for 4 hours at a time, started again by a person. There is no automatic restart. The Studio's own start-up file (`~/.lightning_studio/on_start.sh`) calls `run.sh`, so starting the Studio by hand is all it takes. There are no passwords in these files. The Studio holds one key, which opens only the private repository `swara-audio`. Don't add a card or credits there.

If single rows come out wrong, add them to `redo.json` as `[text, of, line, row, first seed]`. The next run throws those clips away once, makes them again and joins the text again. Seed 60 gives the same reading, another number gives a different one. On the Studio, run `git pull` in `~/swara-code` first so it has the new list.
