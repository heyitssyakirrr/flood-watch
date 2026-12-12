# Project plan: phase by phase

About 8–12 hours a week. **MVP (data pipeline + model) in about 9 weeks; full project in about 14 weeks.**
Each phase lists: goal, steps, what Syakir learns, decisions to make, and when it is done.
Weeks are estimates. If a phase runs long, cut scope, not quality (see "Cut if late").

---

## Phase 0 — Setup and access test (week 1)

**Goal:** remove the biggest risk before writing pipeline code: can the cloud reach JPS?

Steps:
1. Create the GitHub repo, `uv` project, ruff, pytest, pre-commit, `.env.example`.
2. **Azure reach test:** deploy the smallest Azure Function in **Malaysia West**, and one in **Southeast Asia**. Each calls endpoint 1 (station list) once and logs the HTTP status and size. Delete after the test.
3. Set an Azure budget alert at RM20.
4. Create a Databricks Free Edition workspace. Check: can it read from ADLS Gen2? Can it call outside websites? Are Lakeflow Declarative Pipelines available? Record the answers.
5. Run a small JPS client locally: fetch one month for `3115084_` and save the raw JSON.

Learn: Azure basics (resource group, storage account, Function), Databricks workspace tour (catalog, schema, volume, notebook, job), why we test risky things first.

Decisions (write records): where the live collector runs; where raw data lands (ADLS or Databricks Volume).

Done when: reach-test results recorded, repo set up, one raw JSON file saved, Databricks workspace answers recorded.

---

## Phase 1 — Collector and raw layer (weeks 2–3)

**Goal:** get all the data in and keep collecting live. Every day the live collector runs is data you can never get back.

Steps:
1. `JpsClient`: one function per endpoint, timeout, retry with growing wait, max 3–4 requests at once, logging.
2. **Backfill:** 8 key stations, river level + rain, Jan 2017 → now, month by month. Save each response unchanged, compressed, using the layout in decision 0006. Skip months already saved (repeatable).
3. Also save the station list daily (it holds live status and thresholds).
4. **Live collector:** every 3 hours, recent endpoints for the key stations (river: last 7 days; rain: last 3 days) → raw layer (gzip). Runs as a Databricks scheduled Job; home PC as backup (decision 0003). Measure run time and quota use. Compare live readings with history-endpoint readings for the same hours (training-serving skew check). The 15-minute live setup is decided in Phase 6. Also a **monthly job** (2nd of each month) that downloads the full month that just ended (decision 0006).
5. Simple health check: if no new file for 1 hour, send Syakir a message (email or Telegram).
6. Upload raw files to the raw layer (Databricks Volume, decision 0004).

Learn: API ingestion patterns, idempotent loads, partitioned file layout, why raw is never edited, retries and backoff, scheduling.

Decisions: file layout and naming; how often to refresh the station list.

Done when: backfill complete and logged (counts per station-month); live collector has run 48 hours without gaps.

---

## Phase 2 — Clean layer (weeks 3–4)

**Goal:** turn raw JSON into trustworthy, tested Delta tables.

Steps:
0. **Data profiling first** (Databricks notebook, before writing any rule). Answer: is the 100% filled rain in 2017-2019 real, or zeros stored instead of missing (did the river rise while rain said 0)? When are stations offline, and all at once or one by one? Which values are impossible? Which years are good enough to train on?
1. Read raw JSON in Databricks (PySpark) into `clean.water_level_15min` and `clean.rain_15min`, using **Auto Loader** so each run only processes new raw files (decision 0002).
2. Apply the cleaning rules from `docs/data_source_jps.md` section 8, one function per rule, each with a pytest test using a tiny hand-made example.
3. Add quality flags instead of deleting (`is_spike`, `is_missing`, `suspect_zero_fill`), so decisions stay visible.
4. Data quality checks: freshness, `pct_filled` per station-month, value ranges. Use pipeline expectations if available, otherwise Pandera.
5. Use `MERGE` so re-running the job never duplicates rows.

Learn: Spark DataFrames vs pandas, Delta Lake (ACID, `MERGE`, time travel), medallion layers, data quality as code, partitioning, incremental loads and streaming checkpoints (Auto Loader).

Decisions: flag vs delete; resampling method for level (last value) and rain (sum).

Done when: both clean tables built from raw in one run; all cleaning-rule tests pass; a quality summary table exists.

---

## Phase 3 — Serving layer: star schema (weeks 5–6)

**Goal:** a model-ready, query-friendly warehouse, designed like a real team would design it.

Steps:
1. Design first (with Syakir): grain of the fact table, dimensions, keys. Draw it.
2. Tables (first draft; finalise in design):
   - `fact_reading_15min` (station_key, time_key, level_m, rain_mm, severity, quality flags)
   - `dim_station` (old ID, F2 ID, name, river, district, lat/lon, type)
   - `dim_station_threshold` (station_key, normal, alert, warning, danger, valid_from, valid_to) — changes over time (**SCD Type 2**)
   - `dim_station_map` (river station → upstream rain stations; old ID ↔ F2 ID)
   - `dim_date`, `dim_time`
   - `fact_danger_event` (station_key, start, peak, peak_level, end)
3. Pick 5–10 extra upstream rain stations for the key stations (using river names and location).
4. Build the serving tables as **dbt models** (`dbt-databricks`) with dbt tests (unique keys, not null, relationships) (decision 0002).
5. Databricks Job that runs raw → clean → serving (dbt) daily, deployed with Asset Bundles from Git.

Learn: grain, surrogate keys, SCD Type 2, fact vs dimension, how a lakehouse star schema differs from a traditional warehouse (like Public Bank's), dbt models and tests, jobs and bundles.

Decisions: fact grain; SCD type for thresholds; how upstream rain stations are chosen.

Done when: the daily job runs end to end; a SQL query answers "danger events per station per year" in seconds.

---

## Phase 4 — EDA and labels (week 7)

**Goal:** understand the floods and define exactly what the model predicts.

Steps:
1. Questions to answer: how long after heavy rain does each station peak? Which rain stations react first? How rare is Warning level (class balance)? Do 2017–2019 rain values look trustworthy?
2. Define the label: `reaches_warning_within_60min` = 1 if the level reaches Warning in the next 60 minutes **and it is not already at Warning**. Also 30 and 120 minutes as variants.
3. Leakage check: list every feature and when it is known.
4. Write findings at the top of the notebook (5–8 bullets).

Learn: time-series EDA, class imbalance, label design, data leakage.

Decisions: main horizon (60 min suggested); stations in training; train/validation/test years (e.g. train 2017–2023, validate 2024, test 2025–2026; check the Phase 2 profiling first, because 2017–2019 rain looks falsely complete).

Done when: label table built in the serving layer; findings written; split decided.

---

## Phase 5 — Model (weeks 8–9) — **MVP done here**

**Goal:** a model that beats simple rules, measured honestly.

Steps:
1. Features (point-in-time): rain in last 15/60/180 min at the station and upstream; current level; distance below Warning; rise in last 15/30/60 min; hour, month; data-quality flags.
2. Baselines: (a) "rain > 22 mm in the last hour" (DBKL rule); (b) "level at Alert and rising fast".
3. LightGBM across all key stations; class weights for imbalance; tune on validation only.
4. Evaluate on test years: hit rate, false alarm rate, average lead time; plus the Oct–Nov 2026 storms case study.
5. Log every run in MLflow; register the best model.

Learn: feature engineering for time series, time-based validation, precision/recall trade-off, threshold choice, MLflow, SHAP for explaining predictions.

Decisions: alert threshold (balance missed floods vs false alarms); one model for all stations or per station.

Done when: model beats both baselines on test years, results table written, model registered.

---

## Phase 6 — Flood alerts (AI) (weeks 10–11)

**Goal:** turn predictions into safe, readable alerts.

Steps:
1. Live scoring: every 15 min, build features from the latest readings and score.
2. Alert writer: code builds a structured payload (station, level, minutes, probability); the LLM writes 2–3 sentences in BM and English (Pydantic structured output).
3. **Number check guardrail:** extract every number from the LLM text and compare with the payload; regenerate once, else send a template message.
4. Telegram channel for alerts; cooldown so one flood does not send 20 messages.
5. Evaluate: 30 sample alerts checked by hand (accuracy, clarity, BM quality).

Learn: structured output, guardrails, prompt versioning, LLM evaluation, alert fatigue.

Done when: alerts post to Telegram from live data; guardrail tests pass.

---

## Phase 7 — Ask-the-data assistant (AI) (week 12)

**Goal:** answer questions like "Is Sg. Damansara at Kg. Melayu Subang safe now?" from real data, never guesses.

Steps:
1. Tools: `latest_reading(station)`, `active_alerts()`, `station_history(station, hours)`, `find_station(place_name)`.
2. LLM with tool calling (optionally expose the tools as an MCP server, as a learning stretch).
3. Every answer states the reading time and the disclaimer.
4. Test set of 20 questions with expected tool calls.

Learn: tool calling design, agent evaluation, MCP (optional).

Done when: bot answers the 20 test questions correctly with the right tools.

---

## Phase 8 — Dashboard, CI and write-up (weeks 13–14)

Steps: Streamlit dashboard (map, live levels, alerts, model results); decide whether to add a Power BI report on the serving layer (decision 0002); GitHub Actions (ruff + pytest); README with architecture diagram, decisions and limitations; 3-minute demo video; interview prep (STAR stories, design questions).

Done when: public repo + demo video + README that a hiring manager understands in 2 minutes.

---

## Cut if late

1. Phase 7 (assistant) → optional.
2. Dashboard → one simple page.
3. Keep 3 key stations instead of 8 (Kg. Melayu Subang, TTDI Jaya, Penchala).
Never cut: tests for cleaning rules, time-based evaluation, the number check guardrail, the README limitations.

## Resume bullets (fill numbers at the end)

- Built an Azure + Databricks lakehouse (Delta, medallion, star schema) ingesting 15-minute JPS river and rain data for Klang Valley since 2017, with tested data-quality rules.
- Developed a LightGBM flash-flood early-warning model giving **X** minutes average lead time and **Y%** hit rate, vs **Z%** for rule-based alerts; LLM alerts in BM/EN with a number-check guardrail.
