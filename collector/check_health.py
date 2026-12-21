"""Health check: fail when new files stop arriving in the raw layer (decision 0008).

GitHub runs this every 6 hours (.github/workflows/health-check.yml). A failure sends an email.
On this PC, with your own Databricks login:

    $env:DATABRICKS_CONFIG_PROFILE = "<your profile>"
    uv run --group health python collector/check_health.py
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from databricks.sdk import WorkspaceClient
from databricks.sdk.config import Config
from databricks.sdk.errors import NotFound

from floodwatch.config import key_stations, load_yaml
from floodwatch.ingest.health import find_problems


def main() -> None:
    settings = load_yaml("settings")
    parser = argparse.ArgumentParser(description="Check that the raw layer is still growing.")
    parser.add_argument("--root", type=Path, default=Path(settings["paths"]["raw_volume"]))
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=settings["health"]["max_age_hours"],
        help="use 0 to test the alarm",
    )
    args = parser.parse_args()

    # The login comes from environment variables. Retries are short, so when Databricks is down the
    # check fails by itself (and sends an email) before GitHub cancels it. The robot user's secret
    # only allows reading files, so its login must ask for exactly that scope. A personal login
    # (CLI profile) keeps its own scopes.
    health = settings["health"]
    robot_login = bool(os.environ.get("DATABRICKS_CLIENT_ID"))
    client = WorkspaceClient(
        config=Config(
            retry_timeout_seconds=health["retry_timeout_seconds"],
            scopes=health["robot_scopes"] if robot_login else None,
        )
    )

    def list_folder(folder: Path) -> list[str]:
        try:
            return [entry.name for entry in client.files.list_directory_contents(folder.as_posix())]
        except NotFound:
            return []

    station_ids = [station["old_id"] for station in key_stations()]
    now = datetime.now(ZoneInfo(settings["jps"]["timezone"]))
    problems = find_problems(
        list_folder, args.root, station_ids, now, timedelta(hours=args.max_age_hours)
    )

    print(f"Checked {len(station_ids)} stations at {now:%Y-%m-%d %H:%M} (Malaysia time)")
    if problems:
        raise SystemExit("\n".join([f"NOT HEALTHY, {len(problems)} problems:", *problems]))
    print("Healthy: recent files are new enough and last month's history is complete")


if __name__ == "__main__":
    main()
