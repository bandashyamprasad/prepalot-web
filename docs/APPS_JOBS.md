# Apps jobs that run from this public repository (16 Dec 2026)
Separate from the website. Files: `.github/workflows/apps-*.yml`. Do not add website code here.

| Workflow | When (UTC) | Private repo |
|---|---|---|
| apps-mantra-deploy | daily 02:17 | mantra-helper |
| apps-market-deploy | daily 03:00 | market-replay |
| apps-market-replay | weekdays 23:30 | market-replay (stock data to R2) |
| (label data) | removed 16 Dec 2026 | label-reader disabled its monthly rebuild (old data format) |
| apps-android | by hand | mantra-helper, market-replay, ride-tracker, prepalot-app |

Secrets: APPS_REPO_TOKEN, HF_API_KEY (MR_UPLOAD_TOKEN is no longer used), plus the existing CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID
(optional APPS_CLOUDFLARE_API_TOKEN if the existing token cannot deploy Pages or write R2).

Logs and APKs: `export-logs.yml` copies them to R2 `prepalot-store/logs/apps-*` and deletes the run from GitHub.
R2 copies are kept (owner, 16 Dec 2026). R2's free 10 GB is shared with the website.
Timers only run when the repository variable APPS_JOBS_ENABLED is `true`; Run workflow always works.
GitHub's timers can fire hours late here; that is fine for these jobs.
