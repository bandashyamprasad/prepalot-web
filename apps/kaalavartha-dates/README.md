# Kaalavartha festival dates

`apps-kaalavartha-dates.yml` runs `dates.py` every day (and three more times a day when an Eid is within two weeks).
It writes `dates.json` to the R2 bucket `kaalavartha-data`. pinakl.in reads it from there, so a new date needs no
publish and no new app.

## Where the dates come from
- The Python package `holidays` (MIT licence), which computes the calendars of many countries.
- Google's public holiday calendars, the ones anyone can subscribe to.
- date.nager.at (open source), for national days.

A festival is "confirmed" when two sources agree, otherwise "expected". An Eid stays "expected" until three days
before, because it goes by the moon.

## What it will not do
- Change an event that has begun or opens within two days.
- Believe two sources that are more than three days apart, or a single source that suddenly moves a date.
- Let two festivals overlap. The smaller one is shortened or moved; the list of those is in the log under "Clashes".
- Replace the list with a much shorter one.

When something looks wrong the run turns red, the last good dates stay, and the log says what under "Problems"
(Actions tab, or R2 `prepalot-store/logs/apps-kaalavartha-dates/`). The same list is in `dates.json`.

## Change something
- Which sources, how many days an event runs, and which festival is bigger: `tables.py`. The ones made with `small(...)` take the days the big ones leave, one with `beside=True` may run next to another. A festival that this table doesn't know yet runs on the dates built into the game.
- A country's national day: the lines under `_FIXED` in `tables.py`.
- Test without network: `pip install holidays`, then `python test_dates.py`.
- See what a run would change without publishing: Actions tab, this job, Run workflow, tick "Only show what would change".
