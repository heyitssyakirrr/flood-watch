# Klang Valley Flash-Flood Watch

Warns people in the Klang Valley, Malaysia, **before a river reaches Warning level**. It uses live government rain and river readings, a machine learning model, and an LLM that writes the alert in plain Malay and English.

> **This is a prototype, not an official warning service.** Always follow JPS, MetMalaysia and NADMA.

**Status:** in development. This README describes the complete system. [Project status](#project-status) shows which parts are running today.

## The problem

Flash floods hit the Klang Valley again and again. The Department of Irrigation and Drainage (JPS) publishes river and rain readings, but they are raw numbers on a website, and few people watch them during a storm.

There is also very little time. At Kg. Melayu Subang, the river went from Normal to Danger in **30 minutes** on 17 October 2026 and in **45 minutes** on 2 November 2026. By the time the river is high, it is almost too late. Rain is the earlier signal.

## What the system does

- **Predicts** whether a river station will reach Warning level soon (target: within 60 minutes), using rain and river readings.
- **Sends flood alerts** on Telegram, in Malay and English.
- **Shows** the live situation on one dashboard: map, river levels, alerts and model results.
- **Answers questions** such as "How is the river at Kg. Melayu Subang now?" using real readings, never guesses.

## Architecture

```mermaid
flowchart TB
    JPS["JPS Public InfoBanjir<br/>river and rain readings"]

    subgraph DE["Data engineering (Databricks)"]
        RAW["Raw layer (bronze)<br/>JSON exactly as received"]
        CLEAN["Clean layer (silver)<br/>typed, 15-minute steps, quality flags"]
        SERVING["Serving layer (gold)<br/>star schema and model features"]
        RAW -->|Auto Loader + PySpark| CLEAN
        CLEAN -->|dbt| SERVING
    end

    subgraph ML["Forecast"]
        MODEL["LightGBM model<br/>tracked in MLflow"]
        SCORE["Live scoring<br/>every 15 minutes"]
        SAVED["Saved readings<br/>and forecasts"]
        MODEL --> SCORE --> SAVED
    end

    subgraph AI["AI layer"]
        WRITER["Alert writer<br/>LLM + number check"]
        MCP["MCP server<br/>six read-only tools"]
        AGENT["Assistant<br/>Google ADK agent"]
        MCP <--> AGENT
    end

    JPS -->|history once, then every 3 hours| RAW
    JPS -->|latest readings| SCORE
    SERVING -->|training data| MODEL
    SAVED -->|flood expected| WRITER --> TG["Telegram"]
    SAVED --> MCP
    SAVED --> DASH["Streamlit dashboard"]
    AGENT <--> DASH
    AGENT <--> TG
    HEALTH["Health check<br/>GitHub Actions"] -.->|are new files arriving?| RAW
```

## How it works, step by step

1. **Collect.** A one-time download brings in the history since 2017. After that, a scheduled job saves the newest readings every 3 hours.
2. **Clean.** Known problems in the data are fixed or flagged by small, tested rules.
3. **Organise.** The clean readings become a star schema that is easy to query and to train on.
4. **Train.** The model learns from past years and is tested on later years it has never seen.
5. **Forecast.** Every 15 minutes, the latest readings go through the model, and the result is saved.
6. **Warn.** If a flood is expected, code decides to send an alert, an LLM writes it, and a check confirms every number.
7. **Answer.** People can open the dashboard or ask the assistant.

The LLM never decides whether there is a flood. Collecting, cleaning, forecasting and deciding to send an alert are all ordinary code and a tested model.

## Data source

[JPS Public InfoBanjir](https://publicinfobanjir.water.gov.my), covering **8 key river stations** on Sg. Damansara, Sg. Penchala, Sg. Klang and Sg. Bunus.

- River level (metres) and rainfall (mm), normally every 15 minutes, from 2017 until now.
- Each river station has four threshold levels: Normal, Alert, Warning and Danger. These give the model its labels.
- Seven stations are used for flood prediction. Bandar Klang is only used as context, because its level rises and falls with the tide.

## Data engineering

### Collecting

| Job | When | What it saves |
|---|---|---|
| History backfill | Once | Every month since January 2017, river and rain |
| Collector | Every 3 hours | Last 7 days of river level and last 3 days of rain |
| Monthly history | 2nd of each month | The full month that just ended |
| Health check | Every 6 hours | Nothing. It sends an email if new files stop arriving |

- **Overlap on purpose:** each collector run asks for several days, so the next run fills the gap if one is missed.
- **Repeatable:** running a download again never creates duplicates.
- **Polite:** at most 3 requests at once, with a timeout and a growing wait between retries.
- **Independent check:** the health check runs on GitHub, not on Databricks, so it still works if Databricks stops. Its login can only read the raw files.

### Three layers

| Layer | What it holds | Why |
|---|---|---|
| **Raw** (bronze) | JSON exactly as received, compressed | Never edited, so everything can be rebuilt from it |
| **Clean** (silver) | Delta tables of river level and rain in 15-minute steps | One place where data problems are fixed |
| **Serving** (gold) | Star schema, labels and model features | Fast to query and ready for the model |

### Cleaning rules

| Problem in the data | What we do |
|---|---|
| Months or years are missing | Keep the gap and mark it. Long gaps are never filled with guesses |
| One place has two station IDs | Link the old and new ID in a station map |
| Readings come every 5, 15 or 60 minutes | Bring everything to 15-minute steps |
| Impossible rain: negative, or over 100 mm in 15 minutes | Remove it, and flag zeros that probably mean "missing" |
| River level jumps over 1 m and straight back | Flag it as a spike |

Each rule is one function with its own test.

### Star schema

```mermaid
erDiagram
    dim_station ||--o{ fact_reading_15min : has
    dim_date ||--o{ fact_reading_15min : on
    dim_time ||--o{ fact_reading_15min : at
    dim_station ||--o{ fact_danger_event : has
    dim_station ||--o{ dim_station_threshold : has
    dim_station ||--o{ dim_station_map : "linked by"

    fact_reading_15min {
        float level_m
        float rain_mm
        string severity
        string quality_flags
    }
    fact_danger_event {
        timestamp start
        timestamp peak
        float peak_level
        timestamp end
    }
    dim_station_threshold {
        float warning
        float danger
        date valid_from
        date valid_to
    }
```

- **One row of `fact_reading_15min`** is one station at one 15-minute step.
- **Threshold levels keep their history** (slowly changing dimension, type 2), so an old reading is compared with the levels of that time.
- The tables are built with **dbt**, which also tests for duplicate keys, missing values and broken links.

## Flood prediction model

**Question it answers:** will this river station reach Warning level soon, if it is not there already?

- **Model:** LightGBM, which works well on table data.
- **Inputs:** recent rain, current river level, distance to Warning, how fast the river is rising, and the time of year. Only data known at prediction time is used.
- **Testing:** trained on earlier years and tested on later years, never on a random mix.
- **Compared with two simple rules:** "heavy rain in the last hour" and "already at Alert and rising fast". The model must beat both.
- **Measured by:** hit rate (floods caught), false alarm rate, and lead time (minutes of warning). Accuracy is not used: floods are so rare that always saying "no flood" would look accurate.

Results will be added here once the model has been tested.

## AI layer

### Alert writer

Code prepares the facts: station, level, time and probability. An LLM turns them into two or three sentences in Malay and English. Then the **number check** compares every number in the text with the facts. If one is different, the text is written again. If it is still wrong, a fixed template is sent instead.

### Ask-the-data assistant

The assistant is a **Google ADK agent**. It gets its data from an **MCP server**, which other apps, such as Claude Desktop, can use too.

| Tool | What it returns |
|---|---|
| `find_station` | The station that matches a place name |
| `latest_reading` | The newest river level |
| `recent_rain` | Rain in the last hours |
| `station_history` | Past readings for one station |
| `flood_forecast` | The latest saved forecast |
| `active_alerts` | Flood alerts that are active now |

Safety rules are in code, not only in the prompt:
- Every answer shows the time of the reading and a disclaimer.
- Numbers that did not come from a tool are blocked.
- It never says that a place is safe.

It is tested with 60 questions in Malay and English. We measure whether it picks the right tool, whether its numbers match the data, and how fast it answers.

## Tech stack

| Area | Tools |
|---|---|
| Language | Python 3.12, SQL, uv |
| Data platform | Databricks, Delta Lake, Unity Catalog, PySpark, Auto Loader |
| Data modelling | dbt |
| Jobs and deployment | Databricks Jobs and Asset Bundles |
| Machine learning | LightGBM, scikit-learn, MLflow |
| AI | Google ADK, MCP, DeepSeek, Pydantic |
| Delivery | Telegram, Streamlit |
| Quality | pytest, ruff, pre-commit, GitHub Actions |

## Project status

| Part | Status |
|---|---|
| History backfill, collector and monthly job | Running |
| Raw layer and health check | Running |
| Clean layer | Next |
| Star schema | Planned |
| Flood prediction model | Planned |
| Live scoring and Telegram alerts | Planned |
| Assistant and dashboard | Planned |

## Run it yourself

You need [uv](https://docs.astral.sh/uv/) and Git.

```bash
git clone https://github.com/heyitssyakirrr/flood-watch.git
cd flood-watch
uv sync
uv run pytest
```

Check that JPS still answers (this saves nothing):

```bash
uv run python collector/check_jps.py
```

To deploy the collector jobs to your own Databricks workspace, first create the catalog `floodwatch`, the schema `raw` and the Volume `jps`. Then log in with the Databricks CLI:

```bash
databricks auth login
databricks bundle deploy            # test copy, schedules paused
databricks bundle deploy -t prod    # real jobs, schedules on
```

## Repository structure

```text
flood-watch/
├── collector/          # scripts that the jobs run
├── config/             # stations, thresholds, addresses and limits
├── databricks/         # job definitions and notebooks
├── src/floodwatch/
│   ├── ingest/         # JPS client, raw files, health check
│   ├── clean/          # cleaning rules
│   ├── model/          # features, training, evaluation
│   ├── alerts/         # alert writer, number check, Telegram
│   └── assistant/      # tools, MCP server, agent
└── tests/
```

## Limitations

- **The data arrives late.** In our checks, the newest JPS reading was 7 to 75 minutes old. This uses up part of the warning time.
- **The source has no guarantee.** It is a public website, not an official API, so it can change or stop without notice.
- **History has gaps**, mostly in 2019 and 2020.
- **Only 8 stations** are covered. Places far from them are not.
- **A forecast can be wrong.** No alert does not mean no flood.

## Credit

Data: Jabatan Pengairan dan Saliran (JPS) Malaysia, [Public InfoBanjir](https://publicinfobanjir.water.gov.my). The raw dataset is not shared in this repository.
