# 0002 — Add Auto Loader (Phase 2) and dbt (Phase 3) to the stack

- **Date:** 2026-12-02
- **Status:** Accepted (the Power BI part is replaced by 0009: Power BI was dropped)
- **Phase:** 0

## Context
Syakir wants hands-on experience with the most-asked data engineering tools (streaming, orchestration, transformation), not only Databricks notebooks. Time is limited (8–12 h/week), so each addition must teach a lot for little cost. CLAUDE.md says to keep the stack small.

## Options
| Option | Pros | Cons |
|---|---|---|
| Keep current stack | Fastest | Misses streaming/incremental loads and dbt, both common in job ads |
| Add Auto Loader + dbt | Teaches incremental/streaming ideas and SQL modelling with tests; both free and run on Databricks | ~1 extra week; one more tool to learn |
| Add Kafka + Airflow | Famous names | Over-engineering: JPS gives one reading per 15 min; Airflow duplicates Databricks Jobs; extra servers and cost |
| Add Power BI | Strong for consulting clients | Only adds value once the serving layer exists → decide in Phase 8 |

## Decision
Add **Auto Loader** (incremental raw → clean loads, Structured Streaming ideas) in Phase 2 and **dbt** (`dbt-databricks`, serving-layer star schema as tested SQL models) in Phase 3. Do not add Kafka or Airflow. Decide on Power BI in Phase 8.

## Why
Both run inside the free Databricks workspace, so no new servers or cost. Auto Loader teaches "process only new files" and streaming checkpoints without Kafka. dbt is how many teams build warehouse layers: SQL models, tests and documentation in Git. Skipping Kafka and Airflow is a deliberate, explainable choice: the data rate does not need them, and Databricks Jobs already orchestrate the pipeline as a DAG.

## Consequences
- Phase 2 uses Auto Loader to read new raw JSON files; cleaning rules stay as tested Python functions.
- Phase 3 builds `dim_*` and `fact_*` tables as dbt models with dbt tests; the Databricks Job runs dbt as one task.
- Check that dbt runs on Free Edition serverless SQL warehouses (not tested yet).
- About one extra week on the schedule.
