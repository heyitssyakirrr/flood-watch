"""Tests for the JPS client. JPS is faked, so these never touch the network."""

import threading
import time
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from floodwatch.config import load_yaml
from floodwatch.ingest.jps_client import (
    JpsClient,
    JpsError,
    ReplyKind,
    classify_reply,
    month_window,
    raw_path,
)

READINGS = b'{"info": {}, "values": [{"dt": "01/10/2026 00:00", "clean": "14.67"}]}'
NO_RESULT = b'\n\n{"count":0},]}No result'  # copied from a real JPS reply, 12 Dec 2026
ERROR_PAGE = b"<html>Access denied</html>"

Handler = Callable[[httpx.Request], httpx.Response]


def make_client(handler: Handler, waits: list[float] | None = None) -> JpsClient:
    """A client that talks to a fake JPS and records its waits instead of sleeping."""
    waits = waits if waits is not None else []
    return JpsClient(transport=httpx.MockTransport(handler), sleep=waits.append)


def replies(*items: httpx.Response | Exception) -> tuple[Handler, list[httpx.Request]]:
    """A fake JPS that gives these replies in order, plus the list of requests it received."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        item = items[len(seen)]
        seen.append(request)
        if isinstance(item, Exception):
            raise item
        return item

    return handler, seen


def test_month_window_covers_whole_month() -> None:
    assert month_window(2026, 10) == ("01/10/2026 00:00", "31/10/2026 23:59")


def test_month_window_handles_leap_february() -> None:
    assert month_window(2024, 2) == ("01/02/2024 00:00", "29/02/2024 23:59")


def test_raw_path_layout() -> None:
    path = raw_path("water_level", "3115084_", 2026, 10)
    assert path.as_posix().endswith("water_level/station=3115084_/month=2026-10.json")


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (READINGS, ReplyKind.DATA),
        (b'[{"a": "3115084_"}]', ReplyKind.DATA),
        (NO_RESULT, ReplyKind.NO_DATA),
        (b'{"info": {}, "values": []}', ReplyKind.NO_DATA),
        (ERROR_PAGE, ReplyKind.BROKEN),
        (READINGS[:-10], ReplyKind.BROKEN),  # cut off halfway
        (b"", ReplyKind.BROKEN),
        (b"[]", ReplyKind.BROKEN),  # JPS always has stations
        (b'{"error": "oops"}', ReplyKind.BROKEN),
    ],
)
def test_classify_reply(body: bytes, expected: ReplyKind) -> None:
    assert classify_reply(body) is expected


def test_body_is_kept_exactly_as_received() -> None:
    handler, _ = replies(httpx.Response(200, content=NO_RESULT))
    with make_client(handler) as jps:
        result = jps.water_level_month("3115084_", 2005, 1)
    assert result.body == NO_RESULT
    assert result.kind is ReplyKind.NO_DATA


@pytest.mark.parametrize(
    ("call", "endpoint", "expected_params"),
    [
        (lambda jps: jps.station_list(), "station_list", {}),
        (
            lambda jps: jps.water_level_month("3115084_", 2026, 10),
            "water_level_history",
            {"station": "3115084_", "from": "01/10/2026 00:00", "to": "31/10/2026 23:59"},
        ),
        (
            lambda jps: jps.rain_month("3115084_", 2026, 10),
            "rain_history",
            {"station": "3115084_", "from": "01/10/2026 00:00", "to": "31/10/2026 23:59"},
        ),
        (
            lambda jps: jps.water_level_recent("3115084_"),
            "water_level_last7d",
            {"station": "3115084_"},
        ),
        (lambda jps: jps.rain_recent("3115084_"), "rain_last3d", {"station": "3115084_"}),
    ],
)
def test_each_method_calls_its_endpoint(
    call: Callable[[JpsClient], Any], endpoint: str, expected_params: dict[str, str]
) -> None:
    handler, seen = replies(httpx.Response(200, content=READINGS))
    with make_client(handler) as jps:
        call(jps)
    sent = dict(seen[0].url.params)
    assert seen[0].url.path == load_yaml("settings")["jps"]["endpoints"][endpoint]
    assert expected_params.items() <= sent.items()


@pytest.mark.parametrize(
    "failure",
    [
        httpx.Response(503),
        httpx.Response(429),
        httpx.Response(200, content=ERROR_PAGE),
        httpx.ReadTimeout("too slow"),
        httpx.ConnectError("no connection"),
        httpx.DecodingError("corrupted compressed reply"),
    ],
)
def test_temporary_failure_is_retried(failure: httpx.Response | Exception) -> None:
    handler, seen = replies(failure, httpx.Response(200, content=READINGS))
    waits: list[float] = []
    with make_client(handler, waits) as jps:
        assert jps.rain_recent("3115084_").kind is ReplyKind.DATA
    assert len(seen) == 2
    assert waits == [5]


def test_gives_up_after_retries_with_a_growing_wait() -> None:
    handler, seen = replies(*[httpx.Response(503)] * 3)
    waits: list[float] = []
    with make_client(handler, waits) as jps, pytest.raises(JpsError, match="HTTP 503"):
        jps.rain_recent("3115084_")
    assert len(seen) == 3  # 1 try + 2 retries
    assert waits == [5, 10]


def test_refused_request_is_not_retried() -> None:
    handler, seen = replies(httpx.Response(403))
    with make_client(handler) as jps, pytest.raises(JpsError, match="HTTP 403"):
        jps.station_list()
    assert len(seen) == 1


def test_never_more_requests_at_once_than_the_limit() -> None:
    limit = load_yaml("settings")["jps"]["max_concurrent_requests"]
    lock = threading.Lock()
    running = 0
    most_at_once = 0

    def slow_jps(request: httpx.Request) -> httpx.Response:
        nonlocal running, most_at_once
        with lock:
            running += 1
            most_at_once = max(most_at_once, running)
        time.sleep(0.02)
        with lock:
            running -= 1
        return httpx.Response(200, content=READINGS)

    with make_client(slow_jps) as jps:
        threads = [threading.Thread(target=jps.rain_recent, args=("x",)) for _ in range(12)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    assert most_at_once == limit
