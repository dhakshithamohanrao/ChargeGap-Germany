"""Shared helpers for the loaders."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from chargegap.utils.paths import path


def source_dir(cfg: dict) -> Path:
    """data/raw if data_source == 'raw', otherwise the committed data/sample."""
    return path(cfg, "raw" if cfg.get("data_source") == "raw" else "sample")


def read_csv(cfg: dict, name: str) -> pd.DataFrame:
    f = source_dir(cfg) / f"{name}.csv"
    if not f.exists():
        raise FileNotFoundError(
            f"{f} not found. Run `python scripts/make_sample_data.py` or put your download there."
        )
    return pd.read_csv(f, dtype={"district_code": str, "district_id": str})


def norm_code(s: pd.Series) -> pd.Series:
    """District codes (AGS) as 5-digit strings: '9162' -> '09162'."""
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(5)
