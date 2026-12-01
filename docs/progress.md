# Progress

Update this file at the end of every session and every phase.

## Current phase

**Phase 0 — Setup and access test.** In progress (started 29 Nov 2026).

| # | Step | Status |
|---|---|---|
| 1 | Install tools (uv, gh, az, func, databricks CLI) | Done |
| 2 | Repo skeleton (uv, ruff, pytest, pre-commit, config) + GitHub repo `heyitssyakirrr/flood-watch` (public) | Done |
| 3 | Local JPS spike: one month for `3115084_` saved as raw JSON | Done (1 Dec): 2,692 readings, peak 18.47 m on 17 Oct 2026 |
| 4 | Databricks Free Edition sign-up + tour | Next |
| 5 | Cloud reach tests: Databricks notebook + GitHub Actions call JPS | To do |
| 6 | Set up dev automation (hooks, CI, PR loop) | To do |
| 7 | Decision records 0002–0004 + end of phase | To do |

Azure: no account. Chosen option C: free cloud tests first; Azure free account only if those fail.

Findings: JPS readings are text, not numbers; JSON comes labelled `text/html`.

## Done before Claude Code (in Claude chat, 28 Nov 2026)

- Project chosen: Klang Valley Flash-Flood Watch.
- JPS data source tested by hand from Syakir's PC: station list, river level history and rain history all work. History from 2011, usable from 2017.
- EDA done (dashboard: https://claude.ai/artifact/Gt4xY1oriBHXDJHBScgZ8y). 8 key stations picked. 5 data problems found, each with a planned cleaning rule.
- Tech stack and phases agreed (see CLAUDE.md and docs/project_plan.md).

## Next steps

1. Set up the repo (uv, ruff, pytest, pre-commit).
2. Azure reach test (Malaysia West and Southeast Asia).
3. Databricks Free Edition checks (ADLS access, outside web access, declarative pipelines).

## Open questions

- Can Azure reach JPS? (Phase 0)
- Does Databricks Free Edition allow reading from ADLS Gen2, and are Lakeflow Declarative Pipelines available? (Phase 0)
- Are the rain last-7-days endpoints working? (Phase 1)

## Decisions

See `docs/decisions/`.

| # | Decision | Status |
|---|---|---|
| 0001 | Use JPS Public InfoBanjir as the main data source | Accepted |
| 0002 | Where the live collector runs | Pending Phase 0 test |
