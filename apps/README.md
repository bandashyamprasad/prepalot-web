# Cloud jobs for the apps

This folder and the `apps-*.yml` files run jobs for the separate apps. The website has its own workflows, and these don't change them.
The jobs live here because this repository is public, so GitHub doesn't charge minutes for them.

## The jobs

Times are UTC. Add 5 hours 30 minutes for India. GitHub often starts timed jobs hours late here, which is fine for these.

| File in `.github/workflows/` | What it does | When | Reads from |
|---|---|---|---|
| `apps-mantra-deploy.yml` | Publishes the Mantra Helper (Swara Shuddhi) site, if it changed | daily 02:17 | `mantra-helper` |
| `apps-market-deploy.yml` | Publishes the Market Replay (Morcket) site, if it changed | daily 03:00 | `market-replay` |
| `apps-market-replay.yml` | Downloads stock data and uploads it to R2. Code in `apps/market-replay/` and the private repo | weekdays 23:30 | `market-replay` |
| `apps-label-reader.yml` | Refreshes the ingredient data (IngreSense). Code in `apps/label-reader/` | 4th of each month 03:23 | `label-reader` |
| `apps-ingresense-changes.yml` | Checks official sources for bans, new permissions and limit changes and publishes a small dated feed (IngreSense, "Recent changes"). Code in `apps/label-reader/changes.py` | daily 03:40 | Federal Register, EUR-Lex (no keys needed) |
| `apps-cruixo-release.yml` | Builds the signed Cruixo bundle for Play and the test APKs, checks them in an emulator, and puts the files in R2 (`prepalot-store`, `builds/cruixo/vc<code>-run<n>/`). No GitHub artifacts | only when you start it | `ride-tracker` |
| `apps-cruixo-deploy.yml` | Publishes the Cruixo site (cruixo.pinakl.in) | only when you start it | `ride-tracker` |
| `apps-morcket-release.yml` | Builds, signs and checks the Morcket Android app. Files go to R2 `prepalot-store` under `builds/morcket/<version>/`, not to GitHub. Needs the four `MORCKET_...` signing secrets | only when you start it | `market-replay` |
| `apps-pinakl-deploy.yml` | Publishes pinakl.in, if it changed. Started by hand it can also publish the `hosts` or `notify` Worker | daily 02:37 | `pinakl.in` |
| `apps-downloads-publish.yml` | Puts a finished test APK on pinakl.in/downloads: copies it from `prepalot-store` `builds/...` to the bucket `pinakl-apks` and removes the older one | only when you start it | R2 |
| `apps-keepalive.yml` | Asks each app's Supabase project one small question so a quiet week does not pause it (Cruixo, Cruixo spill-over, shared pinakl) | Monday and Thursday 05:11 | nothing |
| `apps-kaalavartha-build.yml` | Builds, signs and checks the Kaalavartha Android app. Source and finished files stay in the private bucket `label-reader-data` (`private/source/kaalavartha/`, `private/builds/kaalavartha/<version>/`) | only when you start it | R2 |
| `apps-kaalavartha-packs-try.yml` | Makes a throwaway Kaalavartha app and tries, on a cloud test phone, the parts of the game that Google Play sends later. Stores nothing | only when you start it | `kaalavartha` |
| `apps-kaalavartha-dates.yml` | Looks up festival and national-day dates for Kaalavartha and writes `dates.json` to R2 `kaalavartha-data`. Code in `apps/kaalavartha-dates/` | daily 01:47, and more often before an Eid | free calendar sources |
| `apps-expiry-check.yml` | Counts the days left on the keys, web addresses and certificates of the apps. At 30 days it opens a GitHub issue, which reaches Shyam by mail. Code in `apps/expiry/` | daily 06:25 | nothing |
| `apps-round.yml` | The daily look: are the sites up, did the timed jobs run, are warnings open? The result goes to `status/round.json`. While something is wrong one GitHub issue stands open, which reaches Shyam by mail. It repairs nothing. Code in `apps/round/` | daily 02:40 | `status/jobs.json` and the sites |
| `apps-timer.yml` | Starts any timed apps job that is more than 2 hours late, because GitHub's own timer is unreliable here. Runs after the hourly PIB trigger | hourly | `status/jobs.json` |
| `apps-android.yml` | Builds a test Android app file | only when you start it | `mantra-helper`, `market-replay`, `ride-tracker` (Cruixo), `prepalot-app` |

The Play Store release build for the Prepalot app stays in the private `prepalot-app` repo, because it uses the signing key.

## Keys and settings (names only, never write the values down here)

In this repository: **Settings > Secrets and variables > Actions**.

| Name | Type | Used for |
|---|---|---|
| `APPS_REPO_TOKEN` | secret | reading the private app repos (Contents: read, Issues: read and write). It expires, so make a new one when jobs fail at checkout |
| `HF_API_KEY` | secret | stock data. It expires every 30 days; see `docs/UPDATE_HF_KEY.md` in `market-replay` |
| `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | secret | publishing the sites (shared with the website) |
| `APPS_CLOUDFLARE_API_TOKEN` | secret, optional | only if you want the apps to use their own Cloudflare token |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_SECRET_ACCESS_KEY_STORE_MEDIA` | secret | uploading files to R2 (shared with the website) |
| `CRUIXO_ESRI_API_KEY` | secret | Cruixo's satellite map key (same value as `ESRI_API_KEY` in `ride-tracker`). The site deploy stops without it |
| `CRUIXO_KEYSTORE_BASE64`, `CRUIXO_KEYSTORE_PASSWORD`, `CRUIXO_KEY_ALIAS`, `CRUIXO_KEY_PASSWORD` | secret | Cruixo's Play upload key (same values as the `ANDROID_*` secrets in `ride-tracker`). Without them the build uses a test key and names the file TEST-KEY-NOT-FOR-PLAY |
| `CRUIXO_SUPABASE_ACCESS_TOKEN` | secret | lets `apps-cruixo-deploy.yml` publish Cruixo's server functions (ride, reviews, resolve). It is an access token of the Pinakl Supabase account. Until it is set that step is skipped and the server can only be published from the PC |
| `APPS_JOBS_ENABLED` | variable | `true` turns the timers on |

`MR_UPLOAD_TOKEN` is no longer used and can be deleted.

The R2 key can write to every bucket, including the website's. A new job should only ever write to its own app's bucket.

## Where files are stored (Cloudflare R2)

| Bucket | What's in it |
|---|---|
| `label-reader-data` | ingredient data the app downloads. `private/` holds the data snapshot and the detailed job log, and the app doesn't serve it |
| `market-replay-data` | stock data under `iex/` |
| `prepalot-store` | run logs under `logs/<workflow file>/<date>/`. App runs start with `logs/apps-`. Cruixo builds under `builds/cruixo/vc<code>-run<n>/` (the `.aab` for Play, `apks/` for phone tests, `BUILD.txt`, `SHA256.txt`, `verify/` screenshots) |
| `kaalavartha-data` | festival dates for Kaalavartha (`dates.json`, copies under `history/`). pinakl.in reads it |
| `prepalot-media` | website audio. Not used by the apps |
| `swara-voice` | chant and song audio made for Swara Shuddhi, put there by pinakl.in (its `docs/REVIEW.md`). Kept under 2 GB by the code. A new bucket also has to be named in `apps-limits-check.yml` |

## Logs

This repository is public, so `export-logs.yml` copies each finished run's log and files to `prepalot-store` and then deletes the run from GitHub. The copies in R2 are kept for good.
Until that happens, anyone signed in to GitHub can see the run's log and download its Android file. Never print a key or private data in a job.

To read an old log: Cloudflare dashboard > R2 > `prepalot-store` > `logs/` > the workflow name > the date.
An Android file you built is in the folder ending `-artifacts` next to its log.
Whether a job last worked is recorded in `status/jobs.json`.

## Free limits (checked 16 Dec 2026)

| Service | Limit | Used |
|---|---|---|
| Cloudflare R2 storage | 10 GB | about 6.9 GB (website audio 5.8, stock data 0.6, ingredient data 0.34, logs and other 0.2). Watch this one |
| Cloudflare Workers and Pages Functions | paid plan, $5 a month: 10 million requests, then billed | not measured |
| Cloudflare Pages | 20,000 files per site, 25 MB per file | well under |
| GitHub Actions | free for this public repo; 2,000 minutes a month for private repos | private use not measured |
| Supabase | 2 free projects, both in use. 500 MB database, 1 GB files, 5 GB downloads each month | website database 131 MB and growing about 50 MB a month |

Each app repo has a fuller table in `docs/free-limits.md`.

## How to do common things

### Run a job now
1. Open the **Actions** tab of this repository.
2. Click the job's name on the left.
3. Click **Run workflow**, choose any options, then click the green button.

### Pause all the timers
1. Go to **Settings > Secrets and variables > Actions > Variables**.
2. Edit `APPS_JOBS_ENABLED` and set it to `false`. Set it back to `true` to resume. **Run workflow** still works while paused.

### Pause one job
1. Open the **Actions** tab and click the job.
2. Click the **...** button at the top right, then **Disable workflow**.

### Change when a job runs
1. Open the job's file in `.github/workflows/` and click the pencil icon.
2. Change the `cron:` line. The five fields are minute, hour, day of month, month and weekday, in UTC.
3. Add `[skip ci]` to the commit message and commit.

### Add a new job
1. Copy `apps-mantra-deploy.yml` and name the copy `apps-<app>-<what>.yml`. The `apps-` prefix keeps its logs together.
2. Change the name (keep it in quotes), the `cron:` line, the `repository:` line and the last step.
3. Keep the `if:` line with `APPS_JOBS_ENABLED`, the `timeout-minutes` line and `persist-credentials: false`.
4. If it reads a repo that the token can't see yet, edit the token on GitHub and add that repo.
5. Commit with `[skip ci]`, run it once by hand, and add a row to the table above.

### When a job fails
Read its log in R2 (see Logs). Common causes are an expired `APPS_REPO_TOKEN` or `HF_API_KEY`.
If timed jobs stop altogether, open the Actions tab; GitHub may show a button to re-enable them.


### When a key runs out
Installed apps go on working on the last published data when a key runs out. Only new data and new versions of the sites stop until it is replaced. All of this can be done in a phone browser (switch on "Desktop site").

1. `APPS_REPO_TOKEN`: on GitHub open your picture, Settings, Developer settings, Personal access tokens, Fine-grained tokens, then `apps-jobs`. Press Regenerate token, choose "No expiration", and copy the new token.
2. Open the `prepalot-web` repo, Settings, Secrets and variables, Actions. Press the pencil beside `APPS_REPO_TOKEN`, paste, save.
3. Open the Actions tab, "Apps: what runs out", Run workflow. When its log says "never runs out", you are finished.

A Cloudflare token is renewed at dash.cloudflare.com, My Profile, API Tokens, the three dots, Roll. Paste it into the secret named in the issue. A Supabase token is made at supabase.com/dashboard/account/tokens. The satellite map key is described in `docs/MAINTENANCE.md` of `ride-tracker`.

## Old build clean-up (monthly)

Workflow `apps-r2-cleanup.yml` runs on the 1st of each month at 03:30 UTC in delete mode. By hand it defaults to a dry run. It only looks in `builds/` of `prepalot-store` and `private/builds/` of `label-reader-data`. It keeps the newest 3 versions of each app (sorted by version number), anything written in the last 6 hours, and every version in `apps/r2-keep.txt`. An app folder it doesn't know, or one with a version name it can't read, is left alone and named in the log, and the other apps are still cleaned. It stops without deleting if an app would be left with fewer than 3 builds. The plan of each run is saved in `prepalot-store/cleanup/`.
To protect a version that went to Play, add a line `app/version` to `apps/r2-keep.txt` (for example `prepalot/vc110`). Do that whenever a build is uploaded to Play, because it may age out of the newest 3. The Morcket and Swara release jobs, which keep only their newest five builds, spare every version in that list too.

`apps-murti-pictures.yml` makes pictures of decorated murtis for Swara Shuddhi with a free model on the runner's own processor. Started by hand; the words for each god are in `apps/murti/prompts.json`.
