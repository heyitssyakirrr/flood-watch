# 0003 — Where the collector runs

- **Date:** 2026-12-02
- **Status:** Accepted (the 15-minute live setup is decided again in Phase 6)
- **Phase:** 0

## Context
We need two kinds of data: **history** (2017 → today) to train the model, and **new readings** after that. The Phase 0 reach test (2 Dec 2026) showed that JPS answers from Databricks Free Edition (AWS, US) with the same bytes as Syakir's home PC, so the cloud is not blocked. Free Edition has an unpublished daily compute quota; going over it stops compute for the rest of the day. Azure needs a card and costs about RM2–6 a month. Research: `docs/research/2026-12-02-collector-hosting.md`.

Key fact: the live endpoint returns the **last 7 days** of readings, so a run every few hours misses nothing. Only live flood alerts (Phase 6) need a run every 15 minutes.

## Options
| Option | Pros | Cons |
|---|---|---|
| A. Backfill once from PC + Databricks Job every 3 hours | RM0, no card; tests scheduling early; lets us compare live vs history data (training-serving skew); insurance if endpoints change | Uses some Free Edition quota; no SLA |
| B. Backfill only; no collector until Phase 6 | Simplest | Scheduling and skew problems found late |
| C. Azure Function every 15 min now | Azure on CV; reliable | Card needed; ~RM2–6/month; 15-min runs not needed until Phase 6 |

## Decision
**A.** One-time history backfill from Syakir's PC (proven to work). A Databricks scheduled Job calls the last-7-days endpoints **every 3 hours** and saves raw JSON to a Databricks Volume. Backup: run the same collector on the home PC (Task Scheduler) if Free Edition limits block the job. In **Phase 6** we decide again where the 15-minute live scoring runs (Databricks, Azure Function in Southeast Asia, or PC), using the quota usage measured in Phases 1–5.

## Why
Test the risky production path early, at no cost, and keep compute use low until it is really needed. Real teams also separate *collection frequency* from *alert frequency* and size each to its need.

## Consequences
- Phase 1 measures job run time and how much quota the collector uses.
- Compress raw responses (gzip); the 7-day windows overlap, so the clean layer must deduplicate.
- Free Edition has no SLA: the project must state "prototype".
- Azure is not used for now; CLAUDE.md stack updated.
