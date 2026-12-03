# 0004 — Raw layer lives in a Databricks Volume

- **Date:** 2026-12-03
- **Status:** Accepted
- **Phase:** 0

## Context
The raw layer stores JPS responses exactly as received. The original plan was Azure Data Lake Storage Gen2 (ADLS), with a Databricks Volume as fallback. Since then: Syakir has no Azure account (decision 0003 keeps Azure out for now), and the Free Edition docs list "custom workspace storage locations" as unsupported and say nothing about connecting S3 or ADLS.

## Options
| Option | Pros | Cons |
|---|---|---|
| A. Databricks Volume (Unity Catalog managed) | Free; no extra account; same place as the clean and serving layers; Auto Loader reads it directly | Tied to the Free Edition workspace; no SLA |
| B. ADLS Gen2 | Industry standard on Azure; independent of Databricks | Needs Azure account and card; Free Edition may not connect to it |
| C. Local disk only | Simplest | Databricks jobs cannot read it; no cloud copy |

## Decision
**A.** Raw files go in a Unity Catalog Volume, e.g. `/Volumes/floodwatch/raw/jps/water_level/station=3115084_/month=2026-10.json.gz`. The one-time backfill runs on Syakir's PC, then the files are uploaded to the Volume. A local copy under `data/raw/` (git-ignored) is kept as backup.

## Why
It is the only option that is free, works with Free Edition, and lets the collector job and Auto Loader use the same storage. A Volume is how Databricks teams store files under Unity Catalog governance. Shortcut for this project: real Azure teams usually put raw data in ADLS so it outlives any one workspace.

## Consequences
- Path layout and file naming are designed in Phase 1.
- Compress raw files (gzip) to keep storage small.
- Back up: keep the local copy of the backfill; Free Edition accounts can be deleted after long inactivity.
- If the project later moves to Azure Databricks, the same layout moves to ADLS with only a path change (paths live in `config/settings.yaml`).
