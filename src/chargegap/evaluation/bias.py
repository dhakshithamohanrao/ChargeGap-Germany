"""Do rural or thin-data districts get systematically under-ranked or worse forecasts?"""

from __future__ import annotations

import numpy as np
import pandas as pd


def bias_check(scores: pd.DataFrame, districts: pd.DataFrame, fc_bt: pd.DataFrame, top_n: int, model: str = "gbm") -> pd.DataFrame:
    d = scores.drop(columns=["district_type"], errors="ignore").merge(districts[["district_id", "district_type"]], on="district_id")
    thin_cut = d["ev_now"].quantile(0.25)
    d["thin_data"] = np.where(d["ev_now"] <= thin_cut, "thin (bottom 25% EVs)", "not thin")
    err = fc_bt[(fc_bt["model"] == model) & (fc_bt["horizon"] == 1)].copy()
    err["ape"] = (err["q50"] - err["actual"]).abs() / err["actual"]
    err["signed_pe"] = (err["q50"] - err["actual"]) / err["actual"]
    e = err.groupby("district_id")[["ape", "signed_pe"]].mean().reset_index()
    d = d.merge(e, on="district_id", how="left")
    rows = []
    for col in ("district_type", "thin_data"):
        for grp, g in d.groupby(col):
            rows.append(
                {
                    "split": col,
                    "group": grp,
                    "districts": len(g),
                    "mean_rank": g["rank"].mean(),
                    "share_in_top": (g["rank"] <= top_n).mean(),
                    "expected_share": top_n / len(d),
                    "forecast_mape_h1": g["ape"].mean(),
                    "forecast_bias_h1": g["signed_pe"].mean(),
                }
            )
    return pd.DataFrame(rows)
