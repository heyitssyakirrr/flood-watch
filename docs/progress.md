# Progress

Update this file at the end of every session and every phase.

## Current phase

**Phase 1 — Collector and raw layer.** In progress (started 12 Dec 2026).

| # | Step | Status |
|---|---|---|
| 1 | JPS client: all endpoints, retries, reply checks, tests | Done (12 Dec), PR #4 |
| 2 | File layout and naming (decision 0006) | Done (12 Dec) |
| 3 | History backfill, 2017 → now, with counts per station-month | Done (12 Dec, 20:41-21:06), PR #5: 1,920 files, 53 MB, 0 failed, 18 with no data |
| 4 | Create the Volume and upload the files | Done (12 Dec): `/Volumes/floodwatch/raw/jps`; all 1,920 files identical to the PC copies (SHA-256) |
| 5 | Collector job every 3 h, daily station list, monthly full-month job (decision 0007) | Done (14 Dec), PR #7. Both jobs tested in `dev`, then turned on in `prod`. First real collector run 14 Dec 02:00: 17 files, 0 failed, overlaps the history at all 8 stations. First scheduled run: 03:10 |
| 6 | Health check (decision 0008), then 48 hours without gaps | Code and tests done (20 Dec). Left: read-only login for GitHub, test the email |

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

1. Health check: create the read-only login, add it to GitHub, test the alarm email.
2. 48 hours without gaps, then `/end-phase`.
3. Until we know why Databricks stopped: open the workspace every 2-3 days, and on 2 January check that the first monthly job ran.

## Collector stopped for 42 hours (18-19 Dec 2026)

- **What happened:** Databricks started no run between 18 Dec 00:10 and 19 Dec 18:10 (13 runs missed). No failed run, so no email. All stations stopped together.
- **Data lost:** none found. The next run covered the gap. Some stations miss a few slots, the same number for river and rain, so probably their own gaps.
- **Cause:** not proven. Nobody had used the workspace since 14 Dec about 02:00 (about 4 days), and the runs came back after a browser login on 19 Dec 17:35. Not found in the Databricks docs. Their status page shows no incident.
- **Quota:** the collector uses about 0.05-0.08 DBU a day, less than on 12-13 Dec when everything worked.
- **Result:** health check outside Databricks (decision 0008). Phase 6 should not depend on Free Edition for live scoring.

## Recent vs history readings (runs on 13 Dec 14:22 and 23:23, and 14 Dec 02:00)

- **Same values:** for the hours found in both, all readings match at all 8 stations, river and rain (training-serving skew check).
- **Rain window starts at midnight:** both runs on 13 Dec returned rain from early on 10 Dec, so "last 3 days" is a little longer than 72 hours.
- **Readings arrive late:** the newest reading was 7 to 52 minutes old at 14:22, 8 to 38 minutes at 23:23 and 15 to 75 minutes at 02:00, depending on the station. This uses up part of the 30-60 minute lead time, so measure it over many runs before Phase 5 fixes the model target.

## Backfill findings (12 Dec 2026)

Share of 15-minute slots with a reading, all 8 key stations:

| | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| River | 76% | 69% | 40% | 48% | 70% | 58% | 75% | 93% | 88% | 84% |
| Rain | 100% | 100% | 100% | 79% | 68% | 55% | 77% | 97% | 92% | 91% |

- Rain for 2017-2019 is suspiciously complete while the river sensors at the same sites have gaps. Probably zeros stored instead of missing (data problem 4).
- September 2020 has no rain data at any of the 8 stations.
- 786 of 960 river months and 883 of 960 rain months are at least 50% filled.

## Open questions

- ~~Can the cloud reach JPS?~~ Yes, from Databricks Free Edition (AWS US), 2 Dec 2026.
- Can Free Edition run a job every 15 minutes within fair-use limits? (test in Phase 1)
- ~~ADLS Gen2 from Free Edition?~~ Not needed: raw layer in a Databricks Volume (decision 0004).
- Lakeflow Declarative Pipelines: docs say "one active pipeline per pipeline type" on Free Edition, so available; confirm hands-on in Phase 2.
- Does dbt run on the Free Edition SQL warehouse? (before Phase 3)
- ~~Are the recent rain endpoints working?~~ Yes, 12 Dec 2026. We use the 3-day one (same fields as the rain history).
- Did the threshold levels change over time? `severity` in 2005 does not match today's levels. (Phase 4, before labels)
- ~~Health-check window?~~ 7 hours (decision 0008).
- Does Free Edition stop scheduled jobs after about 4 days without a person using it? (watch for a second case)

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
| 0007 | Deploy the collector as a Databricks bundle with `dev` and `prod` | Accepted |
| 0008 | Health check on GitHub Actions: warn when the newest file is over 7 hours old | Accepted |
