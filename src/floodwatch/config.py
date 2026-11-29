"""Load project config from `config/*.yaml`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "config"


def load_yaml(name: str, config_dir: Path = CONFIG_DIR) -> dict[str, Any]:
    """Read one YAML file from the config folder, e.g. ``load_yaml("settings")``."""
    path = config_dir / f"{name}.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def key_stations(config_dir: Path = CONFIG_DIR) -> list[dict[str, Any]]:
    """Return the list of key stations from ``stations.yaml``."""
    return load_yaml("stations", config_dir)["key_stations"]
