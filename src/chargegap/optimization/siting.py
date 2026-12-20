"""Where should the next N chargers go? Greedy marginal-gain allocation.

Each charger covers min(its kW, the remaining gap) of required capacity, converted to the
yearly public energy it can serve (DC kW serve more kWh than AC kW), and weighted by the share
of the district's need that is still unmet (a kW helps most where coverage is worst). That
benefit falls as chargers are added, separately per district and charger type, so the greedy
choice is optimal for a count budget (and a good approximation for a euro budget). It is a
coverage model, not a site plan.
"""

from __future__ import annotations

import heapq

import numpy as np
import pandas as pd


def allocate(scored: pd.DataFrame, opt: dict, demand_cfg: dict, budget: float | None = None,
             budget_type: str = "count") -> pd.DataFrame:
    budget = budget if budget is not None else opt["budget_chargers"]
    units = {
        "DC": (opt["dc_kw"], demand_cfg["dc_kwh_per_kw_year"], opt["cost_dc_eur"], "gap_dc_kw", "req_dc_kw"),
        "AC": (opt["ac_kw"], demand_cfg["ac_kwh_per_kw_year"], opt["cost_ac_eur"], "gap_ac_kw", "req_ac_kw"),
    }
    remaining = {(r.district_id, t): max(float(getattr(r, u[3])), 0.0) for r in scored.itertuples() for t, u in units.items()}
    required = {(r.district_id, t): max(float(getattr(r, u[4])), 1.0) for r in scored.itertuples() for t, u in units.items()}

    def gain(did, t):
        kw, kwh, cost, _, _ = units[t]
        rem = remaining[(did, t)]
        g = min(kw, rem) * kwh * (rem / required[(did, t)])
        return g / cost if budget_type == "eur" else g

    heap = [(-gain(d, t), d, t) for (d, t) in remaining if remaining[(d, t)] > 0]
    heapq.heapify(heap)
    alloc: dict[tuple[str, str], int] = {}
    spent = 0.0
    while heap:
        neg, d, t = heapq.heappop(heap)
        cur = gain(d, t)
        if cur <= 0:
            continue
        if -neg > cur + 1e-9:  # stale entry: push back with the current gain
            heapq.heappush(heap, (-cur, d, t))
            continue
        kw, kwh, cost, _, _ = units[t]
        step = 1 if budget_type == "count" else cost
        if spent + step > budget:
            if budget_type == "count":
                break
            continue
        spent += step
        alloc[(d, t)] = alloc.get((d, t), 0) + 1
        remaining[(d, t)] = max(remaining[(d, t)] - kw, 0.0)
        heapq.heappush(heap, (-gain(d, t), d, t))

    rows = []
    for (d, t), n in alloc.items():
        kw, kwh, cost, _, _ = units[t]
        rows.append({"district_id": d, "type": t, "chargers": n, "kw_added": n * kw,
                     "kwh_served": n * kw * kwh, "cost_eur": n * cost})
    out = pd.DataFrame(rows, columns=["district_id", "type", "chargers", "kw_added", "kwh_served", "cost_eur"])
    return out


def apply_allocation(scored: pd.DataFrame, alloc: pd.DataFrame) -> pd.DataFrame:
    """Add allocated kW to supply (returns a copy with ac_kw/dc_kw/points increased)."""
    df = scored.copy()
    for t, kwc, ptc in (("AC", "ac_kw", "ac_points"), ("DC", "dc_kw", "dc_points")):
        a = alloc[alloc["type"] == t].set_index("district_id")
        df[kwc] = df[kwc] + df["district_id"].map(a["kw_added"]).fillna(0)
        df[ptc] = df[ptc] + df["district_id"].map(a["chargers"]).fillna(0)
    return df


def impact(before: pd.DataFrame, after: pd.DataFrame, alloc: pd.DataFrame, top_n: int) -> dict:
    top_before = set(before.nsmallest(top_n, "rank")["district_id"])
    top_after = set(after.nsmallest(top_n, "rank")["district_id"])
    touched = alloc["district_id"].unique()
    pop = before.set_index("district_id")["population"]
    kw = alloc["kw_added"].sum()
    cost = alloc["cost_eur"].sum()
    return {
        "chargers": int(alloc["chargers"].sum()),
        "kw_added": float(kw),
        "cost_eur": float(cost),
        "kw_per_million_eur": float(kw / cost * 1e6) if cost else np.nan,
        "districts_served": int(len(touched)),
        "population_in_served_districts": int(pop.reindex(touched).sum()),
        "districts_leaving_top_list": sorted(top_before - top_after),
        "total_gap_kw_before": float(before[["gap_ac_kw", "gap_dc_kw"]].clip(lower=0).sum().sum()),
        "total_gap_kw_after": float(after[["gap_ac_kw", "gap_dc_kw"]].clip(lower=0).sum().sum()),
    }
