# 0007 — Deploy the collector as a Databricks bundle

- **Date:** 2026-12-13
- **Status:** Accepted (collector confirmed in the test copy, 13 Dec 2026)
- **Phase:** 1

## Context
The collector and the monthly job (decisions 0003, 0006) must run on Databricks on a schedule. They reuse the tested code in `src/floodwatch`. We need a way to get that code, its config files and the schedules onto Databricks.

## Options
| Option | Pros | Cons |
|---|---|---|
| A. Paste into a notebook | Fastest to start | Second copy of the code, no tests or review |
| **B. Bundle with Python scripts** | Code and schedules in Git; one command deploys both | One more config file to learn |
| C. Bundle with a packaged library (wheel) | Common for code shared by many teams | Build step; `config/*.yaml` is outside the package and needs special handling |

## Decision
**B.** `databricks.yml` describes the bundle and `databricks/jobs/*.yml` describes the two jobs. There are two targets:

| Target | Schedules | Writes to |
|---|---|---|
| `dev` (default) | Paused | Volume `jps_dev` |
| `prod` | On | Volume `jps` |

## Why
- What runs is what was reviewed and tested in Git.
- Separate test and production copies are standard practice: a mistake in `dev` cannot touch the real raw layer.
- The scripts use the code in the uploaded folder, so the config files are found the same way as on the PC.

## Consequences
- The first test run failed with `No module named 'floodwatch'`: the `--editable` install did not make our code importable in a script task. Each script now adds `src/` to the Python path itself. The install line stays, because it lists the libraries the jobs need.
- A merge does not deploy. Someone must run `databricks bundle deploy -t prod`. Automatic deployment can come later.
- A failed run sends an email to the person who deployed. That does not cover a run that never starts (for example, quota used up), so step 6 still needs a health check.
- If some stations fail, the rest are saved and the run is marked failed. The next run overlaps and fills the gap.
- The jobs use standard performance mode: slower to start, less quota.
