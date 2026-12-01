"""Phase 0 spike: fetch one month of river level for one station and save the raw JSON.

Run:  uv run python collector/spike_fetch_month.py
"""

from __future__ import annotations

import json

from floodwatch.ingest.jps_client import fetch_water_level_month, raw_path, save_raw

STATION_ID = "3115084_"  # Kg. Melayu Subang, Sg. Damansara
YEAR, MONTH = 2026, 10  # includes the 17 Oct 2026 flood


def main() -> None:
    result = fetch_water_level_month(STATION_ID, YEAR, MONTH)
    print(f"Status: {result.status_code} | type: {result.content_type}")
    print(f"Size: {len(result.body):,} bytes | time: {result.elapsed_seconds}s")
    print(f"Is JSON: {result.is_json}")

    if result.status_code != 200 or not result.is_json:
        print("First 200 chars:", result.body[:200])
        raise SystemExit("Not a valid JPS response; nothing saved.")

    path = raw_path("water_level", STATION_ID, YEAR, MONTH)
    save_raw(result, path)
    print(f"Saved raw file: {path}")

    data = json.loads(result.body)
    values = data["values"]
    # JPS sends levels as text ("14.67"); -9999 / -8888 mean missing.
    valid = [(to_float(v.get("clean")), v) for v in values]
    valid = [(level, v) for level, v in valid if level is not None and level > -1000]
    print(f"Station: {data['info']['name']}")
    print(f"Rows returned: {len(values):,} | valid readings: {len(valid):,}")
    if valid:
        level, peak = max(valid, key=lambda pair: pair[0])
        print(f"Peak level: {level} m at {peak['dt']} ({peak.get('severity')})")


def to_float(value: object) -> float | None:
    """Convert a JPS text value to a number, or None if it is not a number."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


if __name__ == "__main__":
    main()
