import numpy as np
import pandas as pd

from chargegap.evaluation.metrics import coverage, mae, mape, wape
from chargegap.forecasting.adoption import ensemble
from chargegap.forecasting.baselines import growth_forecast, naive_forecast
from chargegap.forecasting.intervals import quantiles, sample_paths


def _toy():
    return pd.DataFrame({"district_id": ["a"] * 4, "year": [2018, 2019, 2020, 2021], "ev": [100.0, 200.0, 400.0, 800.0]})


def test_naive_repeats_last_value():
    f = naive_forecast(_toy(), 2021, [1, 2])
    assert f["q50"].tolist() == [800.0, 800.0]


def test_growth_forecast_continues_trend():
    f = growth_forecast(_toy(), 2021, [1], window=2, cap=5)
    assert abs(f["q50"].iloc[0] - 1600) < 1e-6


def test_metrics():
    y, p = np.array([100, 200]), np.array([110, 180])
    assert mae(y, p) == 15
    assert abs(wape(y, p) - 30 / 300) < 1e-12
    assert abs(mape(y, p) - 0.1) < 1e-12
    assert coverage([1, 5], [0, 0], [2, 2]) == 0.5


def test_intervals_are_ordered_and_widen_with_horizon():
    point = pd.DataFrame({"district_id": ["a", "a", "a"], "year": [2025, 2026, 2027], "q50": [100.0, 120.0, 140.0]})
    rng = np.random.default_rng(0)
    draws = sample_paths(point, rng.normal(0, 0.1, 500), 2024, 400, 42)
    q = quantiles(draws).sort_values("year")
    assert (q["q05"] <= q["q10"]).all() and (q["q10"] <= q["q50"]).all() and (q["q90"] <= q["q95"]).all()
    width = (q["q90"] - q["q10"]) / q["q50"]
    assert width.is_monotonic_increasing


def test_ensemble_is_geometric_mean():
    a = pd.DataFrame({"district_id": ["x"], "year": [2025], "q50": [100.0]})
    b = a.assign(q50=400.0)
    assert abs(ensemble([a, b])["q50"].iloc[0] - 200) < 1e-9


def test_backtest_beats_naive(feat, cfg):
    from chargegap.forecasting.backtest import point_forecasts

    c = 2021
    pts = point_forecasts(feat[feat["year"] <= c], c, [1], cfg)
    actual = feat[feat["year"] == c + 1][["district_id", "ev"]]
    err = {k: wape(v.merge(actual, on="district_id")["ev"], v.merge(actual, on="district_id")["q50"]) for k, v in pts.items()}
    assert err["log_trend"] < err["naive"]
