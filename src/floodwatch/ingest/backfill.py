"""History backfill: download every station-month once, then count what arrived.

Safe to re-run: a station-month that is already saved is skipped.
"""

from __future__ import annotations

import calendar
import csv
import json
import logging
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
from pathlib import Path

from floodwatch.ingest.jps_client import JpsClient, JpsError, ReplyKind, classify_reply
from floodwatch.ingest.raw_store import history_path, read_raw, write_raw

logger = logging.getLogger(__name__)

# The field that holds the reading, per sensor (docs/data_source_jps.md section 3).
READING_FIELD = {"water_level": "clean", "rain": "c15min"}
SENSORS = tuple(READING_FIELD)
SLOT_MINUTES = 15
SLOTS_PER_DAY = 24 * 60 // SLOT_MINUTES
MISSING_BELOW = -1000  # JPS writes -9999 or -8888 for "no reading"


@dataclass(frozen=True)
class Task:
    """One station-month to download."""

    sensor: str
    station_id: str
    year: int
    month: int
    path: Path

    def __str__(self) -> str:
        return f"{self.sensor} {self.station_id} {self.year:04d}-{self.month:02d}"


@dataclass
class BackfillResult:
    """What one backfill run did."""

    saved: int = 0
    no_data: int = 0  # saved too, but JPS had nothing for that month
    skipped: int = 0  # already on disk
    failed: list[Task] = field(default_factory=list)
    stopped_early: bool = False


@dataclass(frozen=True)
class MonthSummary:
    """How complete one saved station-month is."""

    sensor: str
    station_id: str
    month: str
    rows: int
    filled_slots: int  # 15-minute slots with at least one valid reading
    expected_slots: int
    pct_filled: float


def plan_tasks(root: Path, station_ids: Iterable[str], first: date, today: date) -> list[Task]:
    """List every station-month from ``first`` up to today, for both sensors."""
    tasks = []
    for station_id in station_ids:
        for sensor in SENSORS:
            year, month = first.year, first.month
            while (year, month) <= (today.year, today.month):
                unfinished = (year, month) == (today.year, today.month)
                partial_to_day = today.day if unfinished else None
                path = history_path(root, sensor, station_id, year, month, partial_to_day)
                tasks.append(Task(sensor, station_id, year, month, path))
                year, month = (year, month + 1) if month < 12 else (year + 1, 1)
    return tasks


def download(client: JpsClient, task: Task) -> ReplyKind:
    """Fetch one station-month and save the reply as received."""
    fetch = client.water_level_month if task.sensor == "water_level" else client.rain_month
    result = fetch(task.station_id, task.year, task.month)
    write_raw(task.path, result.body)
    return result.kind


def run_backfill(
    client: JpsClient, tasks: list[Task], workers: int, max_failures_in_a_row: int
) -> BackfillResult:
    """Download every task that is not saved yet. One failure does not stop the others.

    Many failures in a row mean JPS is down or refusing us, so the run stops instead of
    sending hundreds more requests.
    """
    todo = [task for task in tasks if not task.path.exists()]
    result = BackfillResult(skipped=len(tasks) - len(todo))
    failures_in_a_row = 0

    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = {pool.submit(download, client, task): task for task in todo}
        for done, future in enumerate(as_completed(futures), start=1):
            task = futures[future]
            try:
                kind = future.result()
            except JpsError:  # already logged by the client
                result.failed.append(task)
                failures_in_a_row += 1
                if failures_in_a_row >= max_failures_in_a_row:
                    logger.error("Stopping: %d failures in a row", failures_in_a_row)
                    result.stopped_early = True
                    break
            else:
                failures_in_a_row = 0
                result.saved += 1
                result.no_data += kind is ReplyKind.NO_DATA
            if done % 50 == 0 or done == len(todo):
                logger.info("%d of %d done (last: %s)", done, len(todo), task)
    finally:  # also on Ctrl+C: drop everything that has not started
        pool.shutdown(wait=True, cancel_futures=True)
    return result


def summarise_month(task: Task, today: date) -> MonthSummary:
    """Count the valid readings in one saved station-month.

    Counts 15-minute slots, not rows, because some stations send a row every 5 minutes.
    """
    body = read_raw(task.path)
    rows = json.loads(body)["values"] if classify_reply(body) is ReplyKind.DATA else []

    slots = set()
    for row in rows:
        if _is_valid(row.get(READING_FIELD[task.sensor])):
            when = datetime.strptime(row["dt"], "%d/%m/%Y %H:%M")
            slots.add(when.replace(minute=when.minute // SLOT_MINUTES * SLOT_MINUTES))

    unfinished = (task.year, task.month) == (today.year, today.month)
    days = today.day if unfinished else calendar.monthrange(task.year, task.month)[1]
    expected = days * SLOTS_PER_DAY
    return MonthSummary(
        sensor=task.sensor,
        station_id=task.station_id,
        month=f"{task.year:04d}-{task.month:02d}",
        rows=len(rows),
        filled_slots=len(slots),
        expected_slots=expected,
        pct_filled=round(100 * len(slots) / expected, 1),
    )


def write_summary(summaries: list[MonthSummary], path: Path) -> None:
    """Save the counts per station-month as CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[column.name for column in fields(MonthSummary)])
        writer.writeheader()
        writer.writerows(asdict(summary) for summary in summaries)


def _is_valid(value: object) -> bool:
    """True for a real number; JPS sends text, and large negatives for missing."""
    try:
        return float(value) > MISSING_BELOW  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
