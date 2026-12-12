"""Client for JPS Public InfoBanjir: one method per endpoint, polite and fault tolerant.

Every method returns the reply exactly as received (a `FetchResult`), or raises `JpsError`
when JPS could not give a usable reply. Parsing and cleaning happen later, in the clean layer.
"""

from __future__ import annotations

import calendar
import json
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Any, Self

import httpx

from floodwatch.config import PROJECT_ROOT, load_yaml

logger = logging.getLogger(__name__)


class JpsError(RuntimeError):
    """JPS gave no usable reply, even after retries."""


class ReplyKind(StrEnum):
    """What a 200 OK reply from JPS really contains."""

    DATA = "data"
    NO_DATA = "no_data"  # JPS answered properly: nothing for this station and period
    BROKEN = "broken"  # error page, cut-off reply, or an unknown format


@dataclass(frozen=True)
class FetchResult:
    """What came back from JPS, kept exactly as received."""

    url: str
    body: bytes
    kind: ReplyKind
    elapsed_seconds: float


def classify_reply(body: bytes) -> ReplyKind:
    """Decide what a 200 OK reply contains, by reading the body.

    The status code and Content-Type cannot be trusted: JPS labels JSON as ``text/html``, and
    sends the invalid JSON ``{"count":0},]}No result`` when it has no data.
    """
    try:
        data = json.loads(body)
    except ValueError:
        is_no_result = body.strip().startswith(b'{"count":0}') and body.strip().endswith(
            b"No result"
        )
        return ReplyKind.NO_DATA if is_no_result else ReplyKind.BROKEN

    if isinstance(data, list):  # station list
        return ReplyKind.DATA if data else ReplyKind.BROKEN
    if isinstance(data, dict) and isinstance(data.get("values"), list):  # readings
        return ReplyKind.DATA if data["values"] else ReplyKind.NO_DATA
    return ReplyKind.BROKEN


def month_window(year: int, month: int) -> tuple[str, str]:
    """Return JPS ``from``/``to`` strings covering one whole month (<= 31 days)."""
    last_day = calendar.monthrange(year, month)[1]
    start = date(year, month, 1).strftime("%d/%m/%Y") + " 00:00"
    end = date(year, month, last_day).strftime("%d/%m/%Y") + " 23:59"
    return start, end


class JpsClient:
    """Fetches raw replies from JPS. Safe to share between threads.

    Use it as a context manager so connections are closed::

        with JpsClient() as jps:
            result = jps.water_level_month("3115084_", 2026, 10)
    """

    def __init__(
        self,
        settings: dict[str, Any] | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Read limits from ``settings.yaml``. ``transport`` and ``sleep`` are for tests."""
        self._settings = settings or load_yaml("settings")["jps"]
        self._sleep = sleep
        self._slots = threading.BoundedSemaphore(self._settings["max_concurrent_requests"])
        self._http = httpx.Client(
            base_url=self._settings["base_url"],
            headers={"User-Agent": self._settings["user_agent"]},
            timeout=self._settings["timeout_seconds"],
            transport=transport,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._http.close()

    def station_list(self) -> FetchResult:
        """All JPS stations nationwide, with location, river and live status."""
        return self._fetch("station_list", {})

    def water_level_month(self, station_id: str, year: int, month: int) -> FetchResult:
        """One month of river level readings for one station (backfill)."""
        return self._fetch("water_level_history", self._month_params(station_id, year, month))

    def rain_month(self, station_id: str, year: int, month: int) -> FetchResult:
        """One month of rain readings for one station (backfill)."""
        params = {"extra": "", **self._month_params(station_id, year, month)}
        return self._fetch("rain_history", params)

    def water_level_recent(self, station_id: str) -> FetchResult:
        """The last 7 days of river level readings for one station (collector)."""
        return self._fetch("water_level_last7d", {"extra": "", "station": station_id})

    def rain_recent(self, station_id: str) -> FetchResult:
        """The last 3 days of rain readings for one station (collector)."""
        return self._fetch("rain_last3d", {"extra": "", "station": station_id})

    def _month_params(self, station_id: str, year: int, month: int) -> dict[str, Any]:
        start, end = month_window(year, month)
        freq = self._settings["datafreq_minutes"]
        return {"station": station_id, "from": start, "to": end, "datafreq": freq}

    def _fetch(self, endpoint: str, params: dict[str, Any]) -> FetchResult:
        """GET one endpoint, retrying temporary failures with a growing wait."""
        label = f"{endpoint} {params.get('station', '')} {params.get('from', '')}".strip()
        attempts = self._settings["max_retries"] + 1

        for attempt in range(1, attempts + 1):
            problem = ""
            try:
                with self._slots:  # never more than max_concurrent_requests at once
                    started = time.perf_counter()
                    response = self._http.get(self._settings["endpoints"][endpoint], params=params)
                    elapsed = round(time.perf_counter() - started, 2)
            except httpx.RequestError as error:  # timeout, connection dropped, corrupted reply...
                problem = repr(error)
            else:
                status = response.status_code
                if status == 200:
                    kind = classify_reply(response.content)
                    if kind is not ReplyKind.BROKEN:
                        return FetchResult(str(response.url), response.content, kind, elapsed)
                    problem = f"unreadable reply: {response.content[:80]!r}"
                elif status == 429 or status >= 500:
                    problem = f"HTTP {status}"
                else:  # e.g. 403 or 404: asking again will not help
                    logger.error("%s failed: HTTP %s, not retrying", label, status)
                    raise JpsError(f"{label}: HTTP {status}")

            logger.warning("%s attempt %d/%d failed: %s", label, attempt, attempts, problem)
            if attempt < attempts:
                self._sleep(self._settings["retry_base_wait_seconds"] * 2 ** (attempt - 1))

        logger.error("%s gave up after %d attempts", label, attempts)
        raise JpsError(f"{label}: {problem}")


def raw_path(sensor: str, station_id: str, year: int, month: int) -> Path:
    """Where one raw response is saved.

    Example: ``data/raw/jps/water_level/station=3115084_/month=2026-10.json``
    """
    root = PROJECT_ROOT / load_yaml("settings")["paths"]["raw_local"]
    return root / sensor / f"station={station_id}" / f"month={year:04d}-{month:02d}.json"


def save_raw(result: FetchResult, path: Path) -> None:
    """Write the response bytes exactly as received. Raw data is never edited."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(result.body)
