
## Old build clean-up (monthly)

Workflow `apps-r2-cleanup.yml` runs on the 1st of each month at 03:30 UTC in delete mode. By hand it defaults to a dry run. It only looks in `builds/` of `prepalot-store` and `private/builds/` of `label-reader-data`. It keeps the newest 3 versions of each app (sorted by version number), anything written in the last 6 hours, and every version in `apps/r2-keep.txt`. It stops without deleting if it meets an unknown app or version folder, or would leave an app with fewer than 3 builds. The plan of each run is saved in `prepalot-store/cleanup/`.
To protect a version that went to Play, add a line `app/version` to `apps/r2-keep.txt` (for example `prepalot/vc110`). Do that whenever a build is uploaded to Play, because it may age out of the newest 3.
