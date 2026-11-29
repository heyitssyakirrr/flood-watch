"""Sanity checks on the config files, so a typo is caught before any pipeline runs."""

from floodwatch.config import key_stations, load_yaml


def test_settings_has_polite_limits() -> None:
    jps = load_yaml("settings")["jps"]
    assert jps["max_concurrent_requests"] <= 4
    assert jps["timeout_seconds"] == 45


def test_eight_key_stations_with_ordered_thresholds() -> None:
    stations = key_stations()
    assert len(stations) == 8
    for s in stations:
        t = s["thresholds"]
        assert t["normal"] < t["alert"] < t["warning"] < t["danger"], s["old_id"]


def test_tidal_station_excluded_from_flood_target() -> None:
    bandar_klang = next(s for s in key_stations() if s["old_id"] == "3014080_")
    assert bandar_klang["in_flood_target"] is False
