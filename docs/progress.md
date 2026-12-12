# Progress

Update this file at the end of every session and every phase.

## Current phase

**Phase 1 — Collector and raw layer.** In progress (started 12 Dec 2026).

| # | Step | Status |
|---|---|---|
| 1 | JPS client: all endpoints, retries, reply checks, tests | Done (12 Dec), PR #4 |
| 2 | File layout and naming (decision 0006) | Done (12 Dec) |
| 3 | History backfill, 2017 → now, with counts per station-month | Script built and tried on 8 files (12 Dec); full run next |
| 4 | Create the Volume and upload the files | |
| 5 | Collector job every 3 h, daily station list, monthly full-month job. **Start within 3 days of the partial-month download** | |
| 6 | Health check, then 48 hours without gaps | |

## Phase 0 — Setup and access test: Done (29 Nov – 3 Dec 2026)

"Done when" check: reach-test results recorded (step 5), repo set up (steps 2, 6), one raw JSON file saved (step 3), Databricks workspace answers recorded (step 5 and open questions). All met.
Changed from the plan: the Azure Function reach test and RM20 budget alert were replaced by a Databricks Free Edition reach test (decision 0003), because there is no Azure account and Databricks reached JPS.

| # | Step | Status |
|---|---|---|
| 1 | Install tools (uv, gh, az, func, databricks CLI) | Done |
| 2 | Repo skeleton (uv, ruff, pytest, pre-commit, config) + GitHub repo `heyitssyakirrr/flood-watch` (public) | Done |
| 3 | Local JPS spike: one month for `3115084_` saved as raw JSON | Done (1 Dec): 2,692 readings, peak 18.47 m on 17 Oct 2026 |
| 4 | Databricks Free Edition sign-up + tour | Done (2 Dec) |
| 5 | Cloud reach test from Databricks Free Edition notebook | Done (2 Dec): **works**. Runs on AWS US (Amazon IP 3.145.x); station list 200 JSON 1.3 MB in 1.3 s; one month 200, 914,877 bytes (identical to home PC) in 2.1 s. JPS is served through a CDN (23.33.x), so no geo-block seen. GitHub Actions test no longer needed |
| 6 | Set up dev automation (hooks, CI, PR loop) | Done (3 Dec): PR #1 merged; CI + branch protection (`protect-main` ruleset) on `main` |
| 7 | Decision records 0004 (raw storage), 0005 (Python 3.12, public repo) | Done (3 Dec), PR #2 merged |

Azure: no account and not needed for now (decisions 0003, 0004). Budget alert skipped because no Azure resources exist.

Findings: JPS readings are text, not numbers; JSON comes labelled `text/html`.

## Done before Claude Code (in Claude chat, 28 Nov 2026)

- Project chosen: Klang Valley Flash-Flood Watch.
- JPS data source tested by hand from Syakir's PC: station list, river level history and rain history all work. History from 2011, usable from 2017.
- EDA done (dashboard: https://claude.ai/artifact/Gt4xY1oriBHXDJHBScgZ8y). 8 key stations picked. 5 data problems found, each with a planned cleaning rule.
- Tech stack and phases agreed (see CLAUDE.md and docs/project_plan.md).

## Next steps

1. Merge the backfill PR, then run `uv run python collector/backfill.py` on Syakir's PC.
2. Review the counts, then create the Volume and upload.

## Open questions

- ~~Can the cloud reach JPS?~~ Yes, from Databricks Free Edition (AWS US), 2 Dec 2026.
- Can Free Edition run a job every 15 minutes within fair-use limits? (test in Phase 1)
- ~~ADLS Gen2 from Free Edition?~~ Not needed: raw layer in a Databricks Volume (decision 0004).
- Lakeflow Declarative Pipelines: docs say "one active pipeline per pipeline type" on Free Edition, so available; confirm hands-on in Phase 2.
- Does dbt run on the Free Edition SQL warehouse? (before Phase 3)
- ~~Are the recent rain endpoints working?~~ Yes, 12 Dec 2026. We use the 3-day one (same fields as the rain history).
- Did the threshold levels change over time? `severity` in 2005 does not match today's levels. (Phase 4, before labels)
- Phase 1 plan step 5 says "alert if no new file for 1 hour", but the collector runs every 3 hours. Set the health-check window to match (e.g. 4 hours) when Phase 1 starts.

## Decisions

See `docs/decisions/`.

| # | Decision | Status |
|---|---|---|
| 0001 | Use JPS Public InfoBanjir as the main data source | Accepted |
| 0002 | Add Auto Loader (Phase 2) and dbt (Phase 3); no Kafka/Airflow; Power BI decided in Phase 8 | Accepted |
| 0003 | Collector: backfill once from PC + Databricks Job every 3 h; 15-min live host decided in Phase 6 | Accepted |
| 0004 | Raw layer in a Databricks Volume (gzip JSON) + local backup | Accepted |
| 0005 | Python 3.12 pinned; public repo from day one | Accepted |
| 0006 | Raw files by station then time; one partial file for the current month; monthly full-month job | Accepted |
