"""Tests for the health check, on a local folder instead of the Volume."""

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from floodwatch.ingest.backfill import SENSORS
from floodwatch.ingest.health import find_problems
from floodwatch.ingest.raw_store import history_path, recent_path, write_raw

STATIONS = ["3115084_", "3015083_"]
MALAYSIA = ZoneInfo("Asia/Kuala_Lumpur")


def list_local(folder: Path) -> list[str]:
    return [p.name for p in folder.iterdir()] if folder.exists() else []


def save_recent(root: Path, run_time: datetime, stations: list[str] = STATIONS) -> None:
    for station in stations:
        for sensor in SENSORS:
            write_raw(recent_path(root, sensor, station, run_time), b"{}")


def save_history(root: Path, year: int, month: int, partial_to_day: int | None = None) -> None:
    for station in STATIONS:
        for sensor in SENSORS:
            write_raw(history_path(root, sensor, station, year, month, partial_to_day), b"{}")


def check(root: Path, *now: int) -> list[str]:
    time = datetime(*now, tzinfo=MALAYSIA)
    return find_problems(list_local, root, STATIONS, time, timedelta(hours=7))


def test_one_missed_run_is_healthy(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    save_recent(tmp_path, datetime(2026, 12, 19, 21, 13))
    assert check(tmp_path, 2026, 12, 20, 3, 14) == []


def test_two_missed_runs_are_reported_for_every_station_and_sensor(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    save_recent(tmp_path, datetime(2026, 12, 18, 0, 13))
    problems = check(tmp_path, 2026, 12, 18, 7, 43)
    assert len(problems) == 4
    assert problems[0] == (
        "recent water_level 3115084_: newest file is 7.5 hours old (2026-12-18 00:13)"
    )


def test_one_stopped_station_is_not_hidden_by_the_others(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    save_recent(tmp_path, datetime(2026, 12, 18, 0, 13))
    save_recent(tmp_path, datetime(2026, 12, 20, 12, 12), stations=["3115084_"])
    problems = check(tmp_path, 2026, 12, 20, 13, 0)
    assert len(problems) == 2
    assert all("3015083_" in problem for problem in problems)


def test_half_written_files_and_empty_folders_do_not_count(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    save_recent(tmp_path, datetime(2026, 12, 19, 21, 13))
    for station in STATIONS:
        for sensor in SENSORS:
            newer = recent_path(tmp_path, sensor, station, datetime(2026, 12, 20, 6, 12))
            newer.parent.mkdir()
            newer.with_name(newer.name + ".tmp").touch()
    assert len(check(tmp_path, 2026, 12, 20, 7, 0)) == 4


def test_no_files_at_all_is_reported(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    problems = check(tmp_path, 2026, 12, 20, 12, 0)
    assert problems[0] == "recent water_level 3115084_: no files at all"


def test_december_history_is_expected_from_3_january(tmp_path: Path) -> None:
    save_history(tmp_path, 2026, 11)
    save_history(tmp_path, 2026, 12, partial_to_day=12)  # does not count as the full month
    save_recent(tmp_path, datetime(2027, 1, 2, 21, 13))
    assert check(tmp_path, 2027, 1, 2, 23, 59) == []
    problems = check(tmp_path, 2027, 1, 3, 0, 0)
    assert len(problems) == 4
    assert problems[0] == "history water_level 3115084_: month=2026-12.json.gz is missing"
