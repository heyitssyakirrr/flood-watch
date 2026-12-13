"""Tests for the collector and the monthly job. JPS is faked, so no network."""

from datetime import date, datetime
from pathlib import Path

import httpx

from floodwatch.ingest.collect import CollectResult, collect_recent, month_tasks, previous_month
from floodwatch.ingest.jps_client import JpsClient
from floodwatch.ingest.raw_store import read_raw

STATIONS = ["3115084_", "3015083_"]
READINGS = b'{"info": {}, "values": [{"dt": "13/12/2026 00:00", "clean": "14.67"}]}'
STATION_LIST = b'[{"a": "3115084_"}]'
NO_RESULT = b'\n\n{"count":0},]}No result'


def collect(
    root: Path, run_time: datetime, readings: bytes = READINGS, broken_station: str = ""
) -> CollectResult:
    """Run the collector against a fake JPS. ``broken_station`` always answers HTTP 503."""

    def jps(request: httpx.Request) -> httpx.Response:
        station = request.url.params.get("station")
        if station is None:
            return httpx.Response(200, content=STATION_LIST)
        return httpx.Response(503 if station == broken_station else 200, content=readings)

    with JpsClient(transport=httpx.MockTransport(jps), sleep=lambda seconds: None) as client:
        return collect_recent(client, root, STATIONS, run_time, workers=3)


def saved_files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_one_run_saves_both_sensors_and_the_station_list(tmp_path: Path) -> None:
    collect(tmp_path, datetime(2026, 12, 13, 15, 10))
    assert saved_files(tmp_path) == {
        "recent/water_level/station=3115084_/date=2026-12-13/time=1510.json.gz",
        "recent/water_level/station=3015083_/date=2026-12-13/time=1510.json.gz",
        "recent/rain/station=3115084_/date=2026-12-13/time=1510.json.gz",
        "recent/rain/station=3015083_/date=2026-12-13/time=1510.json.gz",
        "station_list/date=2026-12-13.json.gz",
    }
    assert read_raw(tmp_path / "station_list/date=2026-12-13.json.gz") == STATION_LIST


def test_station_list_is_saved_once_a_day(tmp_path: Path) -> None:
    collect(tmp_path, datetime(2026, 12, 13, 15, 10))
    same_day = collect(tmp_path, datetime(2026, 12, 13, 18, 10))
    next_day = collect(tmp_path, datetime(2026, 12, 14, 0, 10))
    assert (same_day.skipped, len(same_day.saved)) == (["station_list"], 4)
    assert "station_list" in next_day.saved


def test_same_run_twice_changes_nothing(tmp_path: Path) -> None:
    run_time = datetime(2026, 12, 13, 15, 10)
    collect(tmp_path, run_time)
    again = collect(tmp_path, run_time)
    assert (again.saved, len(again.skipped), again.failed) == ([], 5, [])


def test_one_broken_station_does_not_stop_the_others(tmp_path: Path) -> None:
    result = collect(tmp_path, datetime(2026, 12, 13, 15, 10), broken_station="3115084_")
    assert sorted(result.failed) == ["rain 3115084_", "water_level 3115084_"]
    assert len(result.saved) == 3
    assert not any("3115084_" in path for path in saved_files(tmp_path))


def test_no_data_is_saved_and_reported(tmp_path: Path) -> None:
    result = collect(tmp_path, datetime(2026, 12, 13, 15, 10), readings=NO_RESULT)
    assert (len(result.no_data), len(result.saved), result.failed) == (4, 5, [])


def test_previous_month_crosses_the_year() -> None:
    assert previous_month(date(2027, 1, 2)) == (2026, 12)
    assert previous_month(date(2026, 12, 31)) == (2026, 11)


def test_monthly_job_uses_the_full_month_file_name(tmp_path: Path) -> None:
    tasks = month_tasks(tmp_path, STATIONS, 2026, 12)
    assert len(tasks) == 4
    assert {t.path.name for t in tasks} == {"month=2026-12.json.gz"}  # not the partial file
