"""Minimal client for JPS Public InfoBanjir (Phase 0 spike).

Phase 1 adds retries with a growing wait, concurrency limits and logging.
"""

from __future__ import annotations

import calendar
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from floodwatch.config import PROJECT_ROOT, load_yaml

JPS_DATE_FORMAT = "%d/%m/%Y %H:%M"


@dataclass
class FetchResult:
    """What came back from JPS, kept exactly as received."""

    url: str
    status_code: int
    content_type: str
    body: bytes
    elapsed_seconds: float

    @property
    def is_json(self) -> bool:
        """True when JPS sent JSON. A 200 with an HTML page means we were blocked."""
        return "json" in self.content_type or self.body.lstrip()[:1] in (b"{", b"[")


def month_window(year: int, month: int) -> tuple[str, str]:
    """Return JPS ``from``/``to`` strings covering one whole month (<= 31 days)."""
    last_day = calendar.monthrange(year, month)[1]
    start = date(year, month, 1).strftime("%d/%m/%Y") + " 00:00"
    end = date(year, month, last_day).strftime("%d/%m/%Y") + " 23:59"
    return start, end


def water_level_params(station_id: str, year: int, month: int, datafreq: int) -> dict[str, Any]:
    """Query parameters for the river level history endpoint (endpoint 2)."""
    start, end = month_window(year, month)
    return {"station": station_id, "from": start, "to": end, "datafreq": datafreq}


def fetch_water_level_month(station_id: str, year: int, month: int) -> FetchResult:
    """Fetch one month of river level readings for one river station."""
    jps = load_yaml("settings")["jps"]
    url = jps["base_url"] + jps["endpoints"]["water_level_history"]
    params = water_level_params(station_id, year, month, jps["datafreq_minutes"])
    headers = {"User-Agent": jps["user_agent"]}

    started = time.perf_counter()
    response = httpx.get(url, params=params, headers=headers, timeout=jps["timeout_seconds"])
    elapsed = time.perf_counter() - started

    return FetchResult(
        url=str(response.url),
        status_code=response.status_code,
        content_type=response.headers.get("content-type", ""),
        body=response.content,
        elapsed_seconds=round(elapsed, 2),
    )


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
