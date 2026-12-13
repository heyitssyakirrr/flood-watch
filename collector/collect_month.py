"""Monthly job: download the full month that just ended, for the key stations (decision 0006).

On Databricks this runs on the 2nd of each month (databricks/jobs/monthly_history.yml).
One chosen month:  uv run python collector/collect_month.py --month 2026-11

Safe to re-run: station-months that are already saved are skipped.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# Databricks runs this file inside a Python that is already running, which does not see the
# installed floodwatch package. So point it to src/ ourselves. On the PC this changes nothing.
sys.path.insert(0, str(Path(sys.argv[0]).resolve().parents[1] / "src"))

from floodwatch.config import PROJECT_ROOT, key_stations, load_yaml
from floodwatch.ingest.backfill import run_backfill
from floodwatch.ingest.collect import month_tasks, previous_month
from floodwatch.ingest.jps_client import JpsClient


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    settings = load_yaml("settings")
    parser = argparse.ArgumentParser(description="Download one finished month of JPS history.")
    parser.add_argument(
        "--root", type=Path, default=PROJECT_ROOT / settings["paths"]["raw_local"], help="raw layer"
    )
    parser.add_argument("--month", help="YYYY-MM (default: the month that just ended)")
    args = parser.parse_args()

    today = datetime.now(ZoneInfo(settings["jps"]["timezone"])).date()
    year, month = previous_month(today)
    if args.month:
        chosen = datetime.strptime(args.month, "%Y-%m")
        if (chosen.year, chosen.month) > (year, month):
            parser.error(f"{args.month} has not ended yet")
        year, month = chosen.year, chosen.month

    tasks = month_tasks(args.root, [s["old_id"] for s in key_stations()], year, month)
    with JpsClient() as client:
        result = run_backfill(
            client,
            tasks,
            workers=settings["jps"]["max_concurrent_requests"],
            max_failures_in_a_row=settings["backfill"]["max_failures_in_a_row"],
        )

    print(
        f"{year:04d}-{month:02d} to {args.root}: saved {result.saved} "
        f"(of which {result.no_data} had no data), skipped {result.skipped}, "
        f"failed {len(result.failed)}"
    )
    if result.failed or result.stopped_early:  # marks the Databricks run as failed
        raise SystemExit("Not complete. Run the job again to retry what is missing.")


if __name__ == "__main__":
    main()
