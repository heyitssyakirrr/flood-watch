# Databricks setup

How the raw layer was created on Free Edition (12 Dec 2026). Run once from the repo root.

1. Log in from the PC: `databricks auth login`
2. Create the catalog with SQL in the SQL editor. The CLI command `databricks catalogs create` fails on Free Edition, because it asks for a storage location:

   ```sql
   CREATE CATALOG IF NOT EXISTS floodwatch;
   ```

3. Create the schema and the Volume:

   ```powershell
   databricks schemas create raw floodwatch
   databricks volumes create floodwatch raw jps MANAGED
   ```

4. Upload the backfill (about 4 minutes). It only adds files that are not there yet:

   ```powershell
   databricks fs cp -r data/raw/jps/history dbfs:/Volumes/floodwatch/raw/jps/history
   ```

In Databricks, the files are under **Catalog → floodwatch → raw → Volumes → jps**. The layout is in `docs/decisions/0006-raw-file-layout.md`.

## Jobs

The jobs are described in `databricks.yml` and `databricks/jobs/` (decision 0007).

| Job | Runs (Malaysia time) | Script |
|---|---|---|
| `floodwatch-collector` | Every 3 hours, from 00:10 | `collector/collect_recent.py` |
| `floodwatch-monthly-history` | 04:40 on the 2nd of each month | `collector/collect_month.py` |

Test copy (schedules paused, saves to the Volume `jps_dev`):

```powershell
databricks bundle deploy
databricks bundle run collector
```

Real jobs (schedules on, saves to the Volume `jps`):

```powershell
databricks bundle deploy -t prod
```
