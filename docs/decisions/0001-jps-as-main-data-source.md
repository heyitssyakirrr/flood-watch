# 0001 — Use JPS Public InfoBanjir as the main data source

- **Date:** 2026-11-28
- **Status:** Accepted
- **Phase:** before Phase 0

## Context
The project needs river levels and rainfall for the Klang Valley, every 15 minutes, with years of history and flood labels.

## Options
| Option | Pros | Cons |
|---|---|---|
| JPS Public InfoBanjir | Official readings, 15-min, history from 2011, thresholds give free labels, free | Unofficial endpoints, no licence, gaps, needs cleaning |
| Satellite / gridded rain only (IMERG, ERA5) | Official open data, long history | No river levels, ~10–25 km grid, no labels |
| Collect live data only | No history problems | Months before there is enough data to train |

## Decision
Use JPS Public InfoBanjir for river levels and rainfall. Use IMERG only as a check and backup for rain.

## Why
It is the only source with river levels, thresholds and 15-minute history. Hands-on tests on 28 Nov 2026 confirmed it works and shows real floods (Dec 2021, Oct–Nov 2026).

## Consequences
- Save all raw responses immediately, because the endpoints may change.
- Five cleaning rules are needed (see `docs/data_source_jps.md` section 8).
- Credit JPS; do not re-host the full raw data; state "prototype, not an official warning".
