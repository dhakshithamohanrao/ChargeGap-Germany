"""Load the charging-station register (Bundesnetzagentur layout) and clean it."""

from __future__ import annotations

import pandas as pd

from chargegap.ingestion.common import norm_code, read_csv
from chargegap.utils.logger import get_logger

log = get_logger("chargegap.ingestion.chargers")

DC_PLUGS = ("CCS", "CHAdeMO", "DC")
MAX_KW = 400.0   # above this a value is treated as a data error
DC_MIN_KW = 50.0  # >= 50 kW counts as fast (DC) charging when the plug is unknown


def classify_type(power_kw: pd.Series, plug: pd.Series) -> pd.Series:
    """AC or DC from plug data first, then power."""
    plug = plug.fillna("").astype(str)
    is_dc_plug = plug.str.contains("|".join(DC_PLUGS), case=False, regex=True)
    is_ac_plug = plug.str.contains("Typ 2|Type 2|Schuko|AC", case=False, regex=True)
    out = pd.Series("AC", index=power_kw.index)
    out[is_dc_plug | (~is_ac_plug & (power_kw >= DC_MIN_KW))] = "DC"
    return out


def clean_chargers(raw: pd.DataFrame, last_year: int) -> tuple[pd.DataFrame, dict]:
    """Return the cleaned table and a dict of dropped-row counts with reasons."""
    df = raw.copy()
    dropped: dict[str, int] = {}

    n = len(df)
    df = df.drop_duplicates()
    dropped["exact duplicates"] = n - len(df)

    n = len(df)
    df = df.drop_duplicates(subset="charger_id", keep="first")
    dropped["duplicate charger_id"] = n - len(df)

    df["commissioned_date"] = pd.to_datetime(df["commissioned_date"], errors="coerce")
    n = len(df)
    df = df[df["commissioned_date"].notna()]
    dropped["unparseable date"] = n - len(df)

    n = len(df)
    df = df[df["commissioned_date"].dt.year <= last_year]
    dropped["date after last observed year"] = n - len(df)

    df["power_kw"] = pd.to_numeric(df["power_kw"], errors="coerce")
    n = len(df)
    df = df[df["power_kw"].between(1, MAX_KW)]
    dropped[f"power missing or outside 1-{MAX_KW:.0f} kW"] = n - len(df)

    df["district_id"] = norm_code(df["district_code"])
    df["type"] = classify_type(df["power_kw"], df.get("plug_type", pd.Series("", index=df.index)))
    df = df[["charger_id", "district_id", "commissioned_date", "power_kw", "type", "operator", "lat", "lon"]]
    for reason, k in dropped.items():
        if k:
            log.info("dropped %5d charger rows: %s", k, reason)
    return df.reset_index(drop=True), dropped


def load_chargers(cfg: dict) -> tuple[pd.DataFrame, dict]:
    raw = read_csv(cfg, "chargers")
    log.info("read %d raw charger rows", len(raw))
    return clean_chargers(raw, cfg["years"]["last_observed"])
