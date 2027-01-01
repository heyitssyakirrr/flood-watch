# Data source: JPS Public InfoBanjir

Tested by hand from Syakir's home PC (Malaysia) on 28 Nov 2026. Everything here worked unless marked otherwise.
EDA dashboard: https://claude.ai/artifact/Gt4xY1oriBHXDJHBScgZ8y

---

## 1. Access

- Base URL: `https://publicinfobanjir.water.gov.my`
- No login, no API key, no sign-up. Plain HTTP GET returns JSON.
- Not an official API. Addresses sit under the site's WordPress theme (`/wp-content/themes/enlighten/...`) and **could change without notice**.
- No licence or terms of use found. `robots.txt` returns 403.
  → Credit "Data: Jabatan Pengairan dan Saliran (JPS) Malaysia, Public InfoBanjir". Show derived results; do not re-host the full raw dataset.
- **Network:** works from a normal Malaysian home connection. Also works from Databricks Free Edition (AWS, US), tested 2 Dec 2026. Azure is not tested.
- A browser-like `User-Agent` header is a sensible default. Add a contact note in the header if possible.

## 2. Endpoints

| # | What | Path (after base URL) | Notes |
|---|---|---|---|
| 1 | Station list (live) | `/wp-content/themes/enlighten/data/latestreadingstrendabc.json` | ~1.3 MB, 2,719 stations nationwide, updates every 15 min |
| 2 | River level history | `/wp-content/themes/enlighten/query/searchresultwaterleveldtlead.php?station=<ID>&from=<DD/MM/YYYY HH:mm>&to=<DD/MM/YYYY HH:mm>&datafreq=15` | Max ~31 days per request |
| 3 | Rainfall history | `/wp-content/themes/enlighten/query/searchresultrainfalldthourlylead.php?extra=&station=<ID>&from=<...>&to=<...>&datafreq=15` | Max ~31 days per request |
| 4 | River level, last 7 days | `/wp-content/themes/enlighten/query/getwaterlevellast7dayslead.php?extra=&station=<ID>` | ~220 KB; for the live collector |
| 5 | Rain, last 7 / 3 days | `.../query/getrainfalllast7days.php`, `.../query/getrainfalllast3dayslead.php` | Both work (tested 12 Dec 2026). **We use the 3-day one:** same field names as the rain history, including `c15min`. The 7-day one returns a plain array with other names (`date_time`, `clean_rainfall`) and no `c15min` |
| 6 | Live state table (HTML) | `/index.php/aras-air/data-paras-air/aras-air-data/?state=SEL&district=ALL&station=ALL&lang=en` | HTML, not JSON; backup only |

URL-encode the `from`/`to` values (they contain `/`, a space and `:`).

## 3. Response formats

### 3.1 Station list (endpoint 1)

A JSON array. Field names are single letters:

| Field | Meaning |
|---|---|
| `a` | station ID |
| `b` | station name |
| `c`, `d` | latitude, longitude |
| `e` | district |
| `f` | state (note: KL is `"WILAYAH PERSEKUTUAN KUALA LUMPUR "` with a **trailing space**; always trim) |
| `g`, `h` | river |
| `i` | type: `RF` (rain), `WL` (river level), `RF,WL` (both), or blank |
| `m` | latest river level |
| `n` | live status: Normal, Alert, Warning, Danger, Error, or blank |
| `o`, `p` | threshold reached, amount over it |
| `q` | time of latest reading (`DD/MM/YYYY HH:mm`) |
| `s` | trend |
| `t`–`x` | rainfall values |

### 3.2 River level history (endpoint 2)

```json
{
  "info": {"name": "Sg. Damansara di Kg. Melayu Subang", "normal": "14.6", "alert": "16.4", "warning": "16.9", "danger": "17.4", "count": 8640},
  "values": [{"dt": "17/10/2026 16:15", "raw": ..., "ecm": ..., "clean": 17.36, "final": ..., "severity": "SL_WRN"}, ...]
}
```

- Thresholds **and readings** (`clean`, `raw`, `ecm`, `final`) are **strings** (e.g. `"14.67"`); convert to numbers. Confirmed 1 Dec 2026.
- The response is JSON but is labelled `Content-Type: text/html`; check the body, not the header.
- **No data:** JPS replies 200 OK with the invalid JSON `{"count":0},]}No result`. This means "nothing for this station and period", not an error. An unknown station ID gives the same reply. Seen on all history and recent endpoints tested, 12 Dec 2026.
- **`severity` may follow the threshold levels of that time, not today's:** in Jan 2005, `3115084_` shows `SL_ALT` at 14.9 m, but Alert is 16.4 m today. Check this before building labels (Phase 4).
- `severity`: `SL_NML` Normal, `SL_ALT` Alert, `SL_WRN` Warning, `SL_DNG` Danger, `ERROR`, or `"0"` for an empty slot.
- Use `clean` as the level. Keep the other fields in the raw layer.
- Results come on a **5-minute grid**; most slots are empty. A full 31-day month at 15-minute readings has 2,976 valid readings.
- Missing values: `-9999` (sometimes `-8888`).

### 3.3 Rainfall history (endpoint 3)

```json
{
  "info": {"name": "...", "light": "10", "moderate": "30", "heavy": "60", "veryheavy": "90", "count": ...},
  "values": [{"dt": "...", "raw": ..., "clean": ..., "chourly": ..., "cdaily": ..., "tdaily": ..., "cyearly": ..., "c15min": 23.5}, ...]
}
```

- Use `c15min` (rain in that 15 minutes, mm).
- Some periods (e.g. Dec 2021) return rows every 5 minutes where `c15min` repeats 3 times. Keep only rows at :00, :15, :30, :45.

## 4. Speed and limits

- A 31-day request takes a few seconds. A 1-year request times out.
- Use 3–4 requests at once at most, a 45-second timeout, and up to 2 retries with a growing wait.
- Measured on 28 Nov 2026: about 1,900 month-requests (8 stations × 119 months × 2 sensors) took about 25 minutes.

## 5. Station inventory (Klang Valley box: lat 2.90–3.35, lon 101.40–101.80)

| Item | Count |
|---|---|
| Catalogue entries | 276 |
| Test or mockup entries (filter out by name: "Mockup", "Tapak Pengujian", "Proof of Concept") | 11 |
| Real river-level stations | 158 |
| With usable history in 4 or more of 5 sampled years since 2017 | 34 |
| Only have data in 2026 | 27 |
| No data (or under 2%) in every sampled October | 15 |
| Showing "Error" live (28 Nov 2026 21:00) | 38 |

Most history sits on **old IDs**. F2 IDs only appear from 2023–2025.

## 6. Key stations (MVP)

| Old ID | Short name | River | Normal | Alert | Warning | Danger | Notes |
|---|---|---|---|---|---|---|---|
| `3115084_` | Kg. Melayu Subang | Sg. Damansara | 14.6 | 16.4 | 16.9 | 17.4 | **Main target.** 109 danger events 2017–26. F2 twin: `27897` |
| `3015083_` | TTDI Jaya | Sg. Damansara | 3.5 | 7.3 | 7.8 | 8.3 | Dec 2021 flood. F2 twin: `28039` |
| `3016077_` | Penchala, Jln. 222 | Sg. Penchala | 18 | 21 | 21.5 | 22 | Regular danger events. F2 twin: `27901` |
| `3015001_` | Puchong Drop | Sg. Klang | 7.5 | 9 | 9.5 | 10 | Few events |
| `3016002_` | Jambatan Petaling | Sg. Klang | 14 | 16.81 | 17.81 | 18.81 | No events since 2018; 5-min readings from 2023 |
| `3116074_` | Leboh Pasar | Sg. Klang | 24 | 28.77 | 29.77 | 30.77 | Rare events; many spikes in 2018 |
| `3117403_` | Bunus, Jln. Tun Razak | Sg. Bunus | 31 | 35 | 35.5 | 36 | Rare events |
| `3014080_` | Bandar Klang | Sg. Klang | 2.2 | 2.4 | 2.7 | 3.0 | **Tidal.** Exclude from flood target; use only as context |

Thresholds can change over time. Store them with a valid-from date and re-check monthly.

Each river station has a rain sensor at the same site (type `RF,WL`). More upstream rain stations are added in Phase 5, only if the first model misses floods or warns too late (decision 0009).

## 7. What the floods look like

| Event | Last Normal → first Danger | Peak | Heaviest 15 min of rain | Hours at Danger |
|---|---|---|---|---|
| 17 Oct 2026, Kg. Melayu Subang | 30 min | 18.47 m | 32 mm | 1.8 |
| 2 Nov 2026, Kg. Melayu Subang | 45 min | 18.88 m | 61 mm | 4.3 |
| 18 Dec 2021, TTDI Jaya | slower; long rain over a day | 9.69 m | 17 mm | about 20 |

Two flood types: **fast flash floods** (one intense storm, under 1 hour) and **slow, long floods** (many hours of rain). The model should handle both, but flash floods are the main target.

## 8. The five data problems → cleaning rules

| # | Problem | Evidence | Cleaning rule |
|---|---|---|---|
| 1 | Gaps | Whole months missing; 2019–2020 weak for most stations | Keep gaps as missing (never fill gaps longer than 30 min). Add a `pct_filled` per station-month; train only on station-months ≥ 50% |
| 2 | Two IDs per place | `3115084_` (2011+) and `27897` (2025+) are the same site | `dim_station_map` built by name + location (within ~200 m); history uses the old ID |
| 3 | Different time steps | Hourly before 2016; 15 min from 2017; 5 min at some KL stations from 2023 | Resample to a 15-minute grid. Level: last valid reading in the slot. Rain: sum. Train from 2017 |
| 4 | Bad rain values | 39 station-months (8 stations) with negative rain or >100 mm in 15 min (one ~7,000 mm); share of slots with rain was 1–2% in 2017–2020 vs 3–5% later (zeros stored for missing); repeated 5-min rows | Drop `c15min` < 0 or > 100; keep one row per 15 min; flag station-months whose rain share is far below the station's normal as `suspect_zero_fill`; compare with IMERG satellite rain |
| 5 | Level spikes; tidal station | Many >1 m jumps between two readings (e.g. 381 at Leboh Pasar in 2018); Bandar Klang crosses thresholds with the tide | Flag a jump > 1 m that reverses at the next reading as a spike; exclude tidal stations from labels |

Also: `-9999` / `-8888` → missing; trim text fields; parse `DD/MM/YYYY HH:mm` as Malaysia time (UTC+8) and store UTC as well.

## 9. Other sources (later phases)

| Source | Use | Status |
|---|---|---|
| NASA GPM IMERG (30 min, ~10 km) | Backup and check for JPS rain | Free Earthdata account; not tested |
| MetMalaysia warnings (data.gov.my API) | Feature: "warning active" | Official API; no archive found, so collect live |
| Google Groundsource flood events (Zenodo, Parquet, CC BY 4.0) | Check model against reported floods | Day-level only |
| News articles (The Star, Malay Mail) | LLM-extracted flood events | Optional, Phase 7+ |
| Copernicus DEM, OpenStreetMap | Upstream/downstream links for the station map | Optional |
