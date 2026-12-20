"""Load EV registration statistics (KBA layout)."""

from __future__ import annotations

import pandas as pd

from chargegap.ingestion.common import norm_code, read_csv
from chargegap.utils.logger import get_logger

log = get_logger("chargegap.ingestion.registrations")


def load_registrations(cfg: dict) -> pd.DataFrame:
    df = read_csv(cfg, "registrations")
    df["district_id"] = norm_code(df["district_code"])
    df["period"] = df["year"].astype(int)
    for c in ("bev_count", "phev_count", "total_vehicles"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype("int64")
    log.info("read %d registration rows, years %d-%d", len(df), df.period.min(), df.period.max())
    return df[["district_id", "period", "bev_count", "phev_count", "total_vehicles"]]
