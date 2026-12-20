"""Home-charging proxy from housing structure."""

from __future__ import annotations

import pandas as pd


def housing_features(demo: pd.DataFrame) -> pd.DataFrame:
    """Apartment share means fewer private driveways, so more public-charging need."""
    out = demo[["district_id", "year", "population", "income", "apartment_share"]].copy()
    out["home_charging_proxy"] = 1 - out["apartment_share"]
    return out
