"""Where raw JPS replies are saved, and how. Layout: docs/decisions/0006-raw-file-layout.md."""

from __future__ import annotations

import gzip
import os
from datetime import date, datetime
from pathlib import Path


def history_path(
    root: Path,
    sensor: str,
    station_id: str,
    year: int,
    month: int,
    partial_to_day: int | None = None,
) -> Path:
    """Path of one station-month of history.

    An unfinished month gets its own name (``month=2026-12-partial-to-12``), so the full month
    is a new file later. Auto Loader reads each path once and would skip a replaced file.
    """
    name = f"month={year:04d}-{month:02d}"
    if partial_to_day is not None:
        name += f"-partial-to-{partial_to_day:02d}"
    return root / "history" / sensor / f"station={station_id}" / f"{name}.json.gz"


def recent_folder(root: Path, sensor: str, station_id: str) -> Path:
    """Folder with everything the collector saved for one station and sensor."""
    return root / "recent" / sensor / f"station={station_id}"


def recent_path(root: Path, sensor: str, station_id: str, run_time: datetime) -> Path:
    """Path of one station's recent readings, as downloaded by the collector at ``run_time``."""
    folder = recent_folder(root, sensor, station_id) / f"date={run_time:%Y-%m-%d}"
    return folder / f"time={run_time:%H%M}.json.gz"


def recent_run_time(date_folder: str, file_name: str) -> datetime:
    """Read the collector's run time back from the names made by ``recent_path``."""
    return datetime.strptime(f"{date_folder}/{file_name}", "date=%Y-%m-%d/time=%H%M.json.gz")


def station_list_path(root: Path, day: date) -> Path:
    """Path of the station list saved on one day."""
    return root / "station_list" / f"date={day:%Y-%m-%d}.json.gz"


def write_raw(path: Path, body: bytes) -> None:
    """Compress and save one reply. Raw files are never changed, so an existing file is an error.

    The file is written under a temporary name, then renamed. If the program dies halfway, the
    half-written file never looks like a finished one.
    """
    if path.exists():
        raise FileExistsError(f"Raw files are never overwritten: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(gzip.compress(body))
    os.replace(temporary, path)


def read_raw(path: Path) -> bytes:
    """Return one saved reply exactly as JPS sent it."""
    return gzip.decompress(path.read_bytes())
