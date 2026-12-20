"""Scenario engine: change EV growth, add fast chargers, and recompute the gaps."""

from __future__ import annotations

import numpy as np
import pandas as pd

from chargegap.optimization.siting import allocate, apply_allocation
from chargegap.scoring.gap_score import gap_scores


def run_scenario(
    base: pd.DataFrame,
    weights: dict,
    demand_cfg: dict,
    opt: dict,
    *,
    ev_growth_mult: float = 1.0,
    add_dc: int = 0,
    add_ac: int = 0,
    placement: str = "optimal",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """base: scoring context joined with the EV forecast (columns of context_at + ev).

    ev_growth_mult scales forecast growth on top of today's stock (1.2 = 20% faster growth;
    a proxy for incentives). add_dc/add_ac chargers are placed 'optimal' (greedy on the gap)
    or 'even' (spread over all districts). Returns (scored_before, scored_after_with_chargers).
    """
    df = base.copy()
    growth = df["ev"] / df["ev_now"]
    df["ev"] = df["ev_now"] * (1 + (growth - 1) * ev_growth_mult)
    before = gap_scores(df, weights, demand_cfg)
    if add_dc == 0 and add_ac == 0:
        return before, before
    if placement == "even":
        n = len(df)
        rows = []
        for t, k, kw, cost in (("DC", add_dc, opt["dc_kw"], opt["cost_dc_eur"]), ("AC", add_ac, opt["ac_kw"], opt["cost_ac_eur"])):
            per = np.full(n, k // n)
            per[: k % n] += 1
            rows += [
                {"district_id": d, "type": t, "chargers": int(c), "kw_added": int(c) * kw, "cost_eur": int(c) * cost}
                for d, c in zip(df["district_id"], per, strict=False)
                if c
            ]
        alloc = pd.DataFrame(rows)
    else:
        parts = []
        for t, k in (("DC", add_dc), ("AC", add_ac)):
            if k:
                o = dict(opt)
                # forbid the other type by giving it no gap to fill
                sc = before.copy()
                sc["gap_ac_kw" if t == "DC" else "gap_dc_kw"] = 0
                parts.append(allocate(sc, o, demand_cfg, budget=k))
        alloc = pd.concat(parts, ignore_index=True)
    after_ctx = apply_allocation(df, alloc)
    after = gap_scores(after_ctx, weights, demand_cfg)
    return before, after
