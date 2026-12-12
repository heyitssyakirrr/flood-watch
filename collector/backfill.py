"""Download the JPS history of the key stations to this PC (decision 0006).

Everything:         uv run python collector/backfill.py
One small trial:    uv run python collector/backfill.py --station 3115084_ --from 2026-09

Safe to stop (Ctrl+C) and run again: saved months are skipped.
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo

from floodwatch.config import PROJECT_ROOT, key_stations, load_yaml
from floodwatch.ingest.backfill import (
    SENSORS,
    plan_tasks,
    run_backfill,
    summarise_month,
    write_summary,
)
from floodwatch.ingest.jps_client import JpsClient


def parse_month(text: str) -> date:
    """Turn "2026-09" into the first day of that month."""
    return datetime.strptime(text, "%Y-%m").date()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request is too much

    settings = load_yaml("settings")
    all_ids = [station["old_id"] for station in key_stations()]
    parser = argparse.ArgumentParser(description="Download JPS history for the key stations.")
    parser.add_argument("--station", choices=all_ids, help="only this station (default: all)")
    parser.add_argument(
        "--from", dest="first", default=settings["backfill"]["first_month"], help="YYYY-MM"
    )
    args = parser.parse_args()

    first = parse_month(args.first)
    today = datetime.now(ZoneInfo(settings["jps"]["timezone"])).date()
    root = PROJECT_ROOT / settings["paths"]["raw_local"]
    tasks = plan_tasks(root, [args.station] if args.station else all_ids, first, today)
    print(f"{len(tasks)} station-months, {args.first} to {today:%Y-%m}. Saving to {root}")

    with JpsClient() as client:
        result = run_backfill(
            client,
            tasks,
            workers=settings["jps"]["max_concurrent_requests"],
            max_failures_in_a_row=settings["backfill"]["max_failures_in_a_row"],
        )

    print(
        f"\nSaved {result.saved} (of which {result.no_data} had no data), "
        f"skipped {result.skipped}, failed {len(result.failed)}"
    )

    # Always count everything saved, so a small trial never replaces the full report.
    everything = plan_tasks(root, all_ids, parse_month(settings["backfill"]["first_month"]), today)
    summaries = [summarise_month(task, today) for task in everything if task.path.exists()]
    report = PROJECT_ROOT / settings["paths"]["reports"] / "backfill_summary.csv"
    write_summary(summaries, report)
    print(f"\n{'station':10} {'sensor':12} {'months':>6} {'average filled':>15}")
    for station_id in all_ids:
        for sensor in SENSORS:
            group = [s for s in summaries if (s.station_id, s.sensor) == (station_id, sensor)]
            if group:
                average = sum(s.pct_filled for s in group) / len(group)
                print(f"{station_id:10} {sensor:12} {len(group):>6} {average:>14.1f}%")
    print(f"\nCounts per station-month: {report}")

    if result.failed or result.stopped_early:
        for task in result.failed[:20]:
            print(f"FAILED {task}")
        raise SystemExit("Not complete. Run the same command again to retry what is missing.")


if __name__ == "__main__":
    main()
