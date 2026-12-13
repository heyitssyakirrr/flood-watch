"""Collector: save the newest river and rain readings of the key stations (decision 0007).

On Databricks this runs every 3 hours (databricks/jobs/collector.yml).
On this PC:  uv run python collector/collect_recent.py
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# Databricks runs this file inside a Python that is already running, which does not see the
# installed floodwatch package. So point it to src/ ourselves. On the PC this changes nothing.
sys.path.insert(0, str(Path(sys.argv[0]).resolve().parents[1] / "src"))

from floodwatch.config import PROJECT_ROOT, key_stations, load_yaml
from floodwatch.ingest.collect import collect_recent
from floodwatch.ingest.jps_client import JpsClient


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    settings = load_yaml("settings")
    parser = argparse.ArgumentParser(description="Save the newest readings of the key stations.")
    parser.add_argument(
        "--root", type=Path, default=PROJECT_ROOT / settings["paths"]["raw_local"], help="raw layer"
    )
    args = parser.parse_args()

    started = time.perf_counter()
    run_time = datetime.now(ZoneInfo(settings["jps"]["timezone"]))
    with JpsClient() as client:
        result = collect_recent(
            client,
            args.root,
            [station["old_id"] for station in key_stations()],
            run_time,
            workers=settings["jps"]["max_concurrent_requests"],
        )

    print(
        f"Run {run_time:%Y-%m-%d %H:%M} to {args.root}: saved {len(result.saved)} "
        f"(of which {len(result.no_data)} had no data), skipped {len(result.skipped)}, "
        f"failed {len(result.failed)}, {time.perf_counter() - started:.0f} s"
    )
    if result.failed:  # marks the Databricks run as failed
        raise SystemExit(f"Not complete, the next run should fill it: {sorted(result.failed)}")


if __name__ == "__main__":
    main()
