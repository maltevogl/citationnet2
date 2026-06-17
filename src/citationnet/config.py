"""Read and write the local app configuration."""

import json
import os
from pathlib import Path


def load_config(data_path: Path) -> dict:
    """Return the stored config dict, or {} if missing or unreadable."""
    cfg_file = data_path / "config.json"
    try:
        with cfg_file.open(encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_config(data_path: Path, data: dict) -> None:
    """Write config atomically."""
    cfg_file = data_path / "config.json"
    tmp = cfg_file.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, cfg_file)
