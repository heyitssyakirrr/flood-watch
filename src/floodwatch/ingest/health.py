"""Health check: are new files still arriving in the raw layer? (decision 0008)

It looks only at file names, so nothing is downloaded. How to list a folder is passed in, so the
same check works on the Volume, on a local folder and in tests.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from pathlib import Path

from floodwatch.ingest.backfill import SENSORS
from floodwatch.ingest.collect import month_tasks, previous_month
from floodwatch.ingest.raw_store import recent_folder, recent_run_time

# Gives the names inside one folder, or an empty list if the folder does not exist.
ListFolder = Callable[[Path], list[str]]

# The monthly job runs on the 2nd, so its files are expected from the 3rd.
MONTHLY_JOB_DAYS = timedelta(days=2)


def find_problems(
    list_folder: ListFolder,
    root: Path,
    station_ids: Iterable[str],
    now: datetime,
    max_age: timedelta,
) -> list[str]:
    """Return one line per problem. An empty list means healthy.

    ``now`` must be in Malaysia time, because the file names are.
    """
    station_ids = list(station_ids)
    return [
        *_old_recent_files(list_folder, root, station_ids, now, max_age),
        *_missing_history(list_folder, root, station_ids, now),
    ]


def newest_run_time(list_folder: ListFolder, folder: Path) -> datetime | None:
    """Run time of the newest file in one ``recent`` station folder, or None if it has no file."""
    dates = sorted((name for name in list_folder(folder) if name.startswith("date=")), reverse=True)
    for date in dates:
        files = [name for name in list_folder(folder / date) if name.endswith(".json.gz")]
        if files:
            return recent_run_time(date, max(files))
    return None


def _old_recent_files(
    list_folder: ListFolder, root: Path, station_ids: list[str], now: datetime, max_age: timedelta
) -> list[str]:
    problems = []
    for station_id in station_ids:
        for sensor in SENSORS:
            newest = newest_run_time(list_folder, recent_folder(root, sensor, station_id))
            if newest is None:
                problems.append(f"recent {sensor} {station_id}: no files at all")
                continue
            age = now - newest.replace(tzinfo=now.tzinfo)
            if age > max_age:
                hours = age / timedelta(hours=1)
                problems.append(
                    f"recent {sensor} {station_id}: newest file is {hours:.1f} hours old "
                    f"({newest:%Y-%m-%d %H:%M})"
                )
    return problems


def _missing_history(
    list_folder: ListFolder, root: Path, station_ids: list[str], now: datetime
) -> list[str]:
    year, month = previous_month((now - MONTHLY_JOB_DAYS).date())
    return [
        f"history {task.sensor} {task.station_id}: {task.path.name} is missing"
        for task in month_tasks(root, station_ids, year, month)
        if task.path.name not in list_folder(task.path.parent)
    ]
