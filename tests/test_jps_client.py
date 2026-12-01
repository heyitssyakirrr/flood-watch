"""Tests for the JPS client helpers (no network calls)."""

from floodwatch.ingest.jps_client import FetchResult, month_window, raw_path


def test_month_window_covers_whole_month() -> None:
    assert month_window(2026, 10) == ("01/10/2026 00:00", "31/10/2026 23:59")


def test_month_window_handles_leap_february() -> None:
    assert month_window(2024, 2) == ("01/02/2024 00:00", "29/02/2024 23:59")


def test_raw_path_layout() -> None:
    path = raw_path("water_level", "3115084_", 2026, 10)
    assert path.as_posix().endswith("water_level/station=3115084_/month=2026-10.json")


def test_html_page_is_not_json() -> None:
    blocked = FetchResult("u", 200, "text/html", b"<html>Access denied</html>", 0.1)
    ok = FetchResult("u", 200, "text/html", b'{"info": {}}', 0.1)  # JPS may mislabel JSON
    assert not blocked.is_json
    assert ok.is_json
