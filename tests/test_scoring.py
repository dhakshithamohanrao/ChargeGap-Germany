import json

import pandas as pd

from chargegap.ingestion.drift import check, profile
from chargegap.optimization.siting import allocate
from chargegap.reporting.brief import district_brief, fact_check
from chargegap.scoring.context import context_at
from chargegap.scoring.demand import MAIN, METHOD1, public_demand
from chargegap.scoring.gap_score import gap_scores


def _base(feat):
    ctx = context_at(feat, 2024)
    return ctx.assign(ev=ctx["ev_now"] * 1.5)


def test_apartments_raise_public_demand(feat, cfg, weights):
    b = _base(feat).head(2).copy()
    b["apartment_share"] = [0.2, 0.8]
    for c in ("ev", "equiv_ratio", "net_commuter_ratio", "corridor_index"):
        b[c] = b[c].iloc[0]
    d = public_demand(b, weights, cfg["demand"], MAIN)
    assert d["public_kwh"].iloc[1] > d["public_kwh"].iloc[0]
    d1 = public_demand(b, weights, cfg["demand"], METHOD1)
    assert abs(d1["public_kwh"].iloc[1] - d1["public_kwh"].iloc[0]) < 1e-6  # housing switched off


def test_more_supply_means_smaller_gap(feat, cfg, weights):
    b = _base(feat)
    s1 = gap_scores(b, weights, cfg["demand"]).set_index("district_id")
    s2 = gap_scores(b.assign(dc_kw=b["dc_kw"] + 5000), weights, cfg["demand"]).set_index("district_id")
    assert (s2["gap_dc_kw"] < s1["gap_dc_kw"]).all()
    assert sorted(s1["rank"]) == list(range(1, len(s1) + 1))


def test_siting_respects_budget(feat, cfg, weights):
    s = gap_scores(_base(feat), weights, cfg["demand"])
    a = allocate(s, cfg["optimization"], cfg["demand"], budget=37)
    assert a["chargers"].sum() == 37
    assert (a["chargers"] > 0).all()


def test_brief_fact_check_catches_invented_numbers(feat, cfg, weights):
    s = gap_scores(_base(feat), weights, cfg["demand"]).iloc[0].copy()
    s = pd.concat(
        [
            s,
            pd.Series(
                {
                    "name": "X",
                    "state": "Y",
                    "year": 2026,
                    "rank_q10": 1,
                    "rank_q90": 3,
                    "rank_stability": 0.5,
                    "top_drivers": "Commuter inflow",
                }
            ),
        ]
    )
    text = district_brief(s, 78)
    assert fact_check(text, s, 78) == []
    assert fact_check(text + " It will need 123,456 chargers.", s, 78) == ["123,456"]


def test_drift_detects_schema_and_range_changes():
    ref = profile(pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [0, 1, 2]}))
    ok = profile(pd.DataFrame({"a": [1.5, 2.5, 3.0], "b": [0, 1, 2]}))
    bad = profile(pd.DataFrame({"a": [1.0, 2.0, 500.0]}))
    assert check(ok, ref) == []
    problems = check(bad, ref)
    assert any("missing columns" in p for p in problems) and any("range" in p for p in problems)
    json.dumps(ref)  # profile must be serialisable
