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

## Health check robot user

GitHub checks the raw layer every 6 hours (decision 0008). It logs in as its own robot user (a *service principal*) that can only read the Volume `jps`. Created on 21 Dec 2026:

```powershell
databricks service-principals create --display-name floodwatch-health-check
```

It gets the three read permissions below, nothing more. `<application-id>` is the `applicationId` that the create command prints.

| What | Permission |
|---|---|
| Catalog `floodwatch` | `USE_CATALOG` |
| Schema `floodwatch.raw` | `USE_SCHEMA` |
| Volume `floodwatch.raw.jps` | `READ_VOLUME` |

```powershell
databricks grants update catalog floodwatch --json '{\"changes\":[{\"principal\":\"<application-id>\",\"add\":[\"USE_CATALOG\"]}]}'
databricks grants update schema floodwatch.raw --json '{\"changes\":[{\"principal\":\"<application-id>\",\"add\":[\"USE_SCHEMA\"]}]}'
databricks grants update volume floodwatch.raw.jps --json '{\"changes\":[{\"principal\":\"<application-id>\",\"add\":[\"READ_VOLUME\"]}]}'
```

It also needs one entitlement (a basic pass to use the workspace). Without it, Databricks refuses with "This API is disabled for users without the ... entitlements". In Databricks: **Settings → Identity and access → Service principals → floodwatch-health-check → Configurations → Entitlements**, tick only **Consumer access** (`workspace-consume`), the smallest one.

The secret is made by hand and goes straight into GitHub. It is never saved in a file:

1. In Databricks: **Settings → Identity and access → Service principals → floodwatch-health-check → Secrets → Generate secret**. Lifetime 365 days; scope **Other APIs → files → Read** (the token can only read files; it must match `health.robot_scopes` in `config/settings.yaml`).
2. In GitHub: **repo Settings → Secrets and variables → Actions → New repository secret**, three times:

   | Secret | Value |
   |---|---|
   | `DATABRICKS_HOST` | The workspace address, e.g. `https://dbc-xxxx.cloud.databricks.com` |
   | `DATABRICKS_CLIENT_ID` | The `applicationId` |
   | `DATABRICKS_CLIENT_SECRET` | The secret from step 1 |

The secret expires (Databricks shows the date). Before then, make a new one and replace `DATABRICKS_CLIENT_SECRET`. If it expires, the health check fails with a login error, so you get an email.
