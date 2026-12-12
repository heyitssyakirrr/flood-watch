"""Tests for the raw file layout and the backfill. JPS is faked, so no network."""

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from floodwatch.ingest.backfill import Task, plan_tasks, run_backfill, summarise_month
from floodwatch.ingest.jps_client import JpsClient
from floodwatch.ingest.raw_store import history_path, read_raw, write_raw

TODAY = date(2026, 12, 12)
READINGS = b'{"info": {}, "values": [{"dt": "01/10/2026 00:00", "clean": "14.67"}]}'
NO_RESULT = b'\n\n{"count":0},]}No result'


class FakeJps:
    """Answers every request the same way and counts the requests."""

    def __init__(self, status: int = 200, body: bytes = READINGS) -> None:
        self.status, self.body, self.requests = status, body, 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests += 1
        return httpx.Response(self.status, content=self.body)

    def client(self) -> JpsClient:
        return JpsClient(transport=httpx.MockTransport(self), sleep=lambda seconds: None)


def run(jps: FakeJps, tasks: list[Task], max_failures: int = 10):
    with jps.client() as client:
        return run_backfill(client, tasks, workers=3, max_failures_in_a_row=max_failures)


def test_finished_month_path(tmp_path: Path) -> None:
    path = history_path(tmp_path, "rain", "3115084_", 2026, 10)
    expected = "history/rain/station=3115084_/month=2026-10.json.gz"
    assert path.relative_to(tmp_path).as_posix() == expected


def test_raw_file_gives_back_the_exact_reply(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b.json.gz"
    write_raw(path, NO_RESULT)
    assert read_raw(path) == NO_RESULT
    assert [p.name for p in path.parent.iterdir()] == ["b.json.gz"]  # no .tmp left behind


def test_raw_file_is_never_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "b.json.gz"
    write_raw(path, b"first")
    with pytest.raises(FileExistsError):
        write_raw(path, b"second")
    assert read_raw(path) == b"first"


def test_plan_covers_every_month_and_marks_the_unfinished_one(tmp_path: Path) -> None:
    tasks = plan_tasks(tmp_path, ["3115084_"], date(2025, 11, 1), TODAY)
    river = [t.path.name for t in tasks if t.sensor == "water_level"]
    assert len(river) == 14
    assert len(tasks) == 28  # river + rain
    assert river[:3] == ["month=2025-11.json.gz", "month=2025-12.json.gz", "month=2026-01.json.gz"]
    assert river[-2:] == ["month=2026-11.json.gz", "month=2026-12-partial-to-12.json.gz"]


def test_full_month_is_a_new_file_once_the_month_ends(tmp_path: Path) -> None:
    first = date(2026, 12, 1)
    during = {t.path for t in plan_tasks(tmp_path, ["3115084_"], first, TODAY)}
    after = {t.path for t in plan_tasks(tmp_path, ["3115084_"], first, date(2027, 1, 2))}
    assert not during & after


def test_second_run_downloads_nothing(tmp_path: Path) -> None:
    jps = FakeJps()
    tasks = plan_tasks(tmp_path, ["3115084_"], date(2026, 10, 1), TODAY)
    assert run(jps, tasks).saved == 6
    again = run(jps, tasks)
    assert (again.saved, again.skipped, jps.requests) == (0, 6, 6)


def test_no_data_is_saved_and_counted(tmp_path: Path) -> None:
    tasks = plan_tasks(tmp_path, ["3115084_"], date(2026, 12, 1), TODAY)
    result = run(FakeJps(body=NO_RESULT), tasks)
    assert (result.saved, result.no_data, result.failed) == (2, 2, [])
    assert summarise_month(tasks[0], TODAY).filled_slots == 0


def test_failed_month_saves_nothing_so_the_next_run_retries_it(tmp_path: Path) -> None:
    tasks = plan_tasks(tmp_path, ["3115084_"], date(2026, 12, 1), TODAY)
    assert len(run(FakeJps(status=503), tasks).failed) == 2
    assert not any(task.path.exists() for task in tasks)
    assert run(FakeJps(), tasks).saved == 2


def test_stops_when_jps_keeps_failing(tmp_path: Path) -> None:
    jps = FakeJps(status=403)
    tasks = plan_tasks(tmp_path, ["3115084_"], date(2017, 1, 1), TODAY)
    result = run(jps, tasks, max_failures=5)
    assert result.stopped_early
    assert jps.requests < len(tasks)


def test_summary_counts_slots_not_rows(tmp_path: Path) -> None:
    rows = [
        {"dt": "01/10/2026 00:00", "clean": "14.67"},
        {"dt": "01/10/2026 00:05", "clean": "14.68"},  # same 15-minute slot
        {"dt": "01/10/2026 00:15", "clean": "14.70"},
        {"dt": "01/10/2026 00:30", "clean": "-9999"},  # missing
        {"dt": "01/10/2026 00:45", "clean": None},  # missing
    ]
    path = history_path(tmp_path, "water_level", "3115084_", 2026, 10)
    write_raw(path, json.dumps({"info": {}, "values": rows}).encode())
    summary = summarise_month(Task("water_level", "3115084_", 2026, 10, path), TODAY)
    assert (summary.rows, summary.filled_slots, summary.expected_slots) == (5, 2, 31 * 96)
