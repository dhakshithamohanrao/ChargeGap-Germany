"""Read the worst forecasts and name a cause for each.

Causes come from the labelled events file (data/labelled/known_events.csv) first;
unlabelled errors are classified by direction. Because one national shock (the end of
the purchase subsidy) dominates the very worst errors, the worst forecasts are listed
twice: overall, and outside the policy-shock year, so district-level causes stay visible.
"""

from __future__ import annotations

import pandas as pd


def _cause(r, events: pd.DataFrame) -> tuple[str, str]:
    for ev in events.itertuples():
        y = int(ev.year_from)
        national = ev.district_id == "*"
        if not national and str(ev.district_id).zfill(5) != r.district_id:
            continue
        if ev.cause == "boundary issue" or r.cutoff < y <= r.year or (ev.cause == "data error" and y == r.cutoff):
            return ev.cause, ev.note
    if r.pct_error < 0:
        return "adoption take-off", "Growth accelerated faster than the past trend (steep part of the S-curve)"
    return "slow-down missed", "Growth slowed more than the model expected (S-curve flattening)"


def worst_forecasts(fc_bt: pd.DataFrame, events: pd.DataFrame, districts: pd.DataFrame, n: int = 20, model: str = "gbm") -> pd.DataFrame:
    e = fc_bt[fc_bt["model"] == model].copy()
    e["pct_error"] = (e["q50"] - e["actual"]) / e["actual"]
    e["abs_err"] = e["pct_error"].abs()
    policy_years = {int(x) for x in events.loc[events["district_id"] == "*", "year_from"]}
    sets = {
        "worst overall": e.nlargest(n, "abs_err"),
        "worst outside policy-shock years": e[~e["year"].isin(policy_years)].nlargest(n, "abs_err"),
    }
    out = []
    for label, d in sets.items():
        d = d.copy()
        cn = [_cause(r, events) for r in d.itertuples()]
        d["cause"] = [c for c, _ in cn]
        d["note"] = [x for _, x in cn]
        d["set"] = label
        out.append(d)
    res = pd.concat(out, ignore_index=True).merge(districts[["district_id", "name"]], on="district_id", how="left")
    return res[["set", "district_id", "name", "cutoff", "year", "horizon", "actual", "q50", "pct_error", "cause", "note"]]
