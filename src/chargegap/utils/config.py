"""Configuration loading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from chargegap.utils.paths import ROOT


def _read(name: str) -> dict:
    with open(ROOT / "config" / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def _cached() -> dict:
    return _read("config.yaml")


def load_config() -> dict:
    """Return config/config.yaml as a dict (a fresh copy each call)."""
    import copy

    return copy.deepcopy(_cached())


def load_weights() -> dict:
    return _read("weights.yaml")


def load_districts_mapping() -> dict:
    return _read("districts.yaml")


def config_dir() -> Path:
    return ROOT / "config"
