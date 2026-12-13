"""Collector: save the newest readings of every key station, again and again.

Each run downloads the last 7 days (river) and 3 days (rain). The runs overlap on purpose, so a
missed or failed run is filled by the next one. Duplicates are removed in the clean layer.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from functools import partial
from pathlib import Path

from floodwatch.ingest.backfill import SENSORS, Task
from floodwatch.ingest.jps_client import FetchResult, JpsClient, JpsError, ReplyKind
from floodwatch.ingest.raw_store import history_path, recent_path, station_list_path, write_raw

logger = logging.getLogger(__name__)


@dataclass
class CollectResult:
    """What one collector run did. Each entry names a download, e.g. ``rain 3115084_``."""

    saved: list[str] = field(default_factory=list)
    no_data: list[str] = field(default_factory=list)  # saved too, but JPS had nothing
    skipped: list[str] = field(default_factory=list)  # already saved
    failed: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Download:
    name: str
    path: Path
    fetch: Callable[[], FetchResult]


def collect_recent(
    client: JpsClient, root: Path, station_ids: Iterable[str], run_time: datetime, workers: int
) -> CollectResult:
    """Save recent river and rain readings, plus the station list on the first run of each day.

    One failure does not stop the others.
    """
    downloads = [
        _Download("station_list", station_list_path(root, run_time.date()), client.station_list)
    ]
    for station_id in station_ids:
        for sensor in SENSORS:
            fetch = client.water_level_recent if sensor == "water_level" else client.rain_recent
            path = recent_path(root, sensor, station_id, run_time)
            downloads.append(_Download(f"{sensor} {station_id}", path, partial(fetch, station_id)))

    result = CollectResult(skipped=[d.name for d in downloads if d.path.exists()])
    todo = [d for d in downloads if d.name not in result.skipped]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_save, download): download for download in todo}
        for future in as_completed(futures):
            name = futures[future].name
            try:
                kind = future.result()
            except JpsError:  # already logged by the client
                result.failed.append(name)
                continue
            result.saved.append(name)
            if kind is ReplyKind.NO_DATA:
                logger.warning("%s: JPS has no recent readings", name)
                result.no_data.append(name)
    return result


def previous_month(today: date) -> tuple[int, int]:
    """Year and month of the last month that has fully ended."""
    last_day = today.replace(day=1) - timedelta(days=1)
    return last_day.year, last_day.month


def month_tasks(root: Path, station_ids: Iterable[str], year: int, month: int) -> list[Task]:
    """The downloads for one finished month (monthly job). Run them with ``run_backfill``."""
    return [
        Task(sensor, station_id, year, month, history_path(root, sensor, station_id, year, month))
        for station_id in station_ids
        for sensor in SENSORS
    ]


def _save(download: _Download) -> ReplyKind:
    result = download.fetch()
    write_raw(download.path, result.body)
    return result.kind
