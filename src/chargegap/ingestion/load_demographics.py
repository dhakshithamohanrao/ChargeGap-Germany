"""Load demographics, commuting and traffic context tables."""

from __future__ import annotations

import pandas as pd

from chargegap.ingestion.common import norm_code, read_csv


def _base(cfg: dict, name: str) -> pd.DataFrame:
    df = read_csv(cfg, name)
    df["district_id"] = norm_code(df["district_code"])
    df["year"] = df["year"].astype(int)
    return df.drop(columns=["district_code"])


def load_demographics(cfg: dict) -> pd.DataFrame:
    df = _base(cfg, "demographics").rename(columns={"income_eur": "income"})
    return df[["district_id", "year", "population", "income", "apartment_share"]]


def load_commuting(cfg: dict) -> pd.DataFrame:
    return _base(cfg, "commuting")[["district_id", "year", "in_commuters", "out_commuters"]]


def load_traffic(cfg: dict) -> pd.DataFrame:
    return _base(cfg, "traffic")[["district_id", "year", "motorway_km", "avg_daily_traffic"]]


def load_districts(cfg: dict) -> pd.DataFrame:
    df = read_csv(cfg, "districts")
    df["district_id"] = norm_code(df["district_id"])
    return df
