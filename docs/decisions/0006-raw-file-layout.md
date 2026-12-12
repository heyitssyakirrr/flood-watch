# 0006 — Raw file layout, partial month and monthly job

- **Date:** 2026-12-12
- **Status:** Accepted
- **Phase:** 1

## Context
The raw layer will hold about 1,900 history files plus new files from every collector run. The layout must make any station-month easy to find, show what is missing, and work with Auto Loader (Phase 2). By default, Auto Loader reads each file path **once**: if a file is replaced under the same name, the new content is skipped without an error.

## Options
| Option | Pros | Cons |
|---|---|---|
| **A. By station, then time** | Easy to find one station; easy to see missing months; folder names become columns | Many small folders |
| B. By download date | Natural for daily feeds | Hard to find one station or see gaps |
| C. One flat folder | Simplest | Messy; no columns from folder names |

## Decision
**A**, with history and recent readings kept apart. Files are gzip-compressed and never changed after saving.

```text
raw/jps/
├── history/<water_level|rain>/station=3115084_/month=2026-10.json.gz
├── history/<water_level|rain>/station=3115084_/month=2026-12-partial-to-12.json.gz
├── recent/<water_level|rain>/station=3115084_/date=2026-12-12/time=1500.json.gz
└── station_list/date=2026-12-12.json.gz
```

Three jobs write these files:

| Job | Runs | Downloads |
|---|---|---|
| Backfill | Once, on Syakir's PC | Jan 2017 → today, including one partial file for the current month |
| Collector | Every 3 hours, on Databricks | River last 7 days, rain last 3 days |
| Monthly job | On the 2nd of each month, on Databricks | The full month that just ended |

## Why
- `station=...` and `month=...` folder names are a common standard (Hive-style partitioning) that Databricks can read as columns.
- The unfinished month has its own file name, so the full month is a new path and Auto Loader reads it. The day is in the name in case a second partial file is needed.
- The monthly job fills gaps after a collector outage and picks up later corrections. Real teams call this reconciliation.

## Consequences
- The same reading appears in several files. The clean layer must keep one row per station per time.
- The collector must start within 3 days of the partial download (recent rain covers 3 days). Otherwise download a newer partial file first.
- "No data" replies are saved as received. They are not valid JSON, so the Phase 2 load must expect them.
- The monthly job is extra work in Phase 1 (step 5).
