"""Check that every JPS endpoint we use still works. Saves nothing.

Run:  uv run python collector/check_jps.py
"""

from __future__ import annotations

import logging

from floodwatch.config import key_stations
from floodwatch.ingest.jps_client import JpsClient, JpsError, ReplyKind

YEAR, MONTH = 2026, 10  # includes the 17 Oct 2026 flood
EMPTY_CHECK = "a month before records"  # JPS should say "no data" here


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    station = key_stations()[0]
    station_id = station["old_id"]
    print(f"Station: {station['name']} ({station_id})")

    failures = 0
    with JpsClient() as jps:
        checks = {
            "station list": lambda: jps.station_list(),
            "river level, one month": lambda: jps.water_level_month(station_id, YEAR, MONTH),
            "rain, one month": lambda: jps.rain_month(station_id, YEAR, MONTH),
            "river level, last 7 days": lambda: jps.water_level_recent(station_id),
            "rain, last 3 days": lambda: jps.rain_recent(station_id),
            EMPTY_CHECK: lambda: jps.water_level_month(station_id, 1990, 1),
        }
        for name, fetch in checks.items():
            try:
                result = fetch()
            except JpsError as error:
                failures += 1
                print(f"{name:26} FAILED: {error}")
            else:
                expected = ReplyKind.NO_DATA if name == EMPTY_CHECK else ReplyKind.DATA
                if result.kind is not expected:
                    failures += 1
                    print(f"{name:26} FAILED: expected {expected}, got {result.kind}")
                    continue
                size = len(result.body)
                print(f"{name:26} {result.kind:8} {size:>10,} bytes {result.elapsed_seconds:>6}s")

    if failures:
        raise SystemExit(f"{failures} check(s) failed.")


if __name__ == "__main__":
    main()
